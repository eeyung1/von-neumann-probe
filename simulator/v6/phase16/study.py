"""Compare early line restoration with Phase 14 on common mission draws."""
from collections import Counter
import json

import numpy as np

from research.v6.phase10.audit.polytope import OUTAGES, score
from research.v6.phase10.verify_evidence import require
from ..adaptive import budget
from ..design import ROOT
from ..lineage import EXTRA, P3, inspect_builds
from ..phase7.stress import bounds, decision
from ..phase8.emergency import E, MODES, provision
from ..phase11.mission import jobs
from ..phase11.study import inputs_for
from ..phase11.workshops import count_below, draws
from ..phase13.control import BUDGET, MULT, RESERVES, Controller
from ..phase14.engine import commission, startups
from ..phase15.engine import ARM
from ..phase15.study import RESULTS as PREVIOUS, files

DIR = ROOT/"phase16"
PLAN = json.loads((DIR/"plan.json").read_text())
RESULTS = DIR/"results.json"
TAIL = PLAN["alpha"]/(2*len(OUTAGES)*len(MODES)*len(PLAN["rules"]))


class Repair(Controller):
    def __init__(self, n, rule, uniform):
        super().__init__(ARM.policy(), n, ARM.cost, 0)
        self.rule = rule
        self.uniform = uniform
        self.attempted = np.zeros(n, bool)
        self.restored = np.zeros(n, bool)

    def transition(self, binary, g, live, lag, event, starts):
        # Retention is observed only after the normal order has been placed.
        old = self.active.copy()
        commission(self, binary, g, live, lag, event, starts)
        if g >= 2 or self.rule == "control":
            return
        lost = count_below(event.retention, old, self.policy.retain) < old
        attempt = lost & ~self.attempted
        if self.rule == "founder":
            attempt &= self.balance >= PLAN["wh"]
            self.balance -= attempt*PLAN["wh"]
        self.attempted |= attempt
        restored = attempt & (self.uniform < PLAN["success"])
        self.restored |= restored
        if self.rule == "immediate":
            self.active += restored
        else:
            # Available after one intervening production generation.
            self.pending += restored


def path(binary, inputs, case, events, starts, rule, uniform):
    data, enabled, backup, handoff = inputs
    d, losses = budget(provision(2)[0], binary)
    n = len(handoff)
    fleet = Repair(n, rule, uniform)
    live = np.ones((n, 1), bool)
    bad = np.zeros_like(live)
    lag = np.zeros(live.shape)
    unsafe = np.zeros(n, bool)
    outcomes = {}
    for g, (gen, loss) in enumerate(zip(data.gens, losses, strict=True)):
        ready = fleet.allocate(live & ~gen.power[:, None], lag)
        use = enabled[:, g]
        hours = (d.hours-(~use)*EXTRA["hours"])[:, None]
        for mode in MODES if g == 5 else (None,):
            active, source, finish = jobs(d, g, len(loss), ready, bad, lag, case, hours,
                                          data, backup, handoff, mode)
            children, defects, _, _ = inspect_builds(d, data, g, loss, active, source,
                                                      P3["inheritance"], enabled=use)
            if g == 5:
                outcomes[mode] = ((children & ~defects).sum(axis=1) >= 50) & ~unsafe & ~defects.any(axis=1)
                continue
            live, bad, lag = children, defects, finish
            if g == 0:
                first = live[:, :2].copy()
            unsafe |= defects.any(axis=1)
            fleet.transition(binary, g, live, lag, events[g], starts)
    charge = PLAN["wh"]*fleet.attempted if rule == "founder" else 0
    spent = BUDGET-fleet.balance
    require(np.all(spent == (fleet.paid+MULT*RESERVES)*ARM.cost+charge), "charge mismatch")
    return first, outcomes, (fleet.attempted, fleet.restored, spent)


def block(job):
    label, i = job
    seed, n = PLAN["seed"], PLAN["block"]
    inputs, case = inputs_for(seed, label, i, n)
    events = draws(seed, i, n)
    starts = startups(ARM, np.random.default_rng([seed, i, 14]).random((2, n, RESERVES)))
    uniform = np.random.default_rng([seed, i, 16]).random(n)
    rows = {}
    for rule in PLAN["rules"]:
        args = inputs, case, events, starts, rule, uniform
        first, binary, b = path(True, *args)
        other, three, t = path(False, *args)
        require(np.array_equal(first, other), "founder mismatch")
        choose = first.all(axis=1)
        attempt, success, spent = (np.where(choose, x, y) for x, y in zip(b, t, strict=True))
        out = {m: np.where(choose, binary[m], three[m]) for m in MODES}
        if rule == "control":
            reference = out
        rows[rule] = dict(attempts=int(attempt.sum()), restored=int(success.sum()),
                          peak_wh=int(spent.max()))
        for m, ok in out.items():
            rows[rule][m] = dict(ok=int(ok.sum()), wins=int((ok & ~reference[m]).sum()),
                                 losses=int((~ok & reference[m]).sum()))
    return label, rows


def report(cells, label):
    intervals = {m: bounds(c["ok"], PLAN["n"], TAIL) for m, c in cells.items()}
    conditional = {k: score({m: x[k] for m, x in intervals.items()}, OUTAGES[label])
                   for k in ("rate", "lower", "upper")}
    joint = {k: v*(1-PLAN["shared_loss"])**5 for k, v in conditional.items()}
    joint["status"] = decision(joint["lower"], joint["upper"], .95)
    # Difference of minimized rates cannot exceed the largest mode win rate.
    cap = max(bounds(c["wins"], PLAN["n"], .05/60)["upper"] for c in cells.values())
    return dict(counts=cells, conditional=conditional, joint=joint, gain_cap=cap)


def run(execute=map):
    require(files() == json.loads(PREVIOUS.read_text())["files"], "phase 15 inputs changed")
    per_module = provision(2)[1]["max_draw_per_module_kwh"]+PLAN["wh"]/2000
    require(per_module <= E["energy_kwh"], "clearance budget exhausted")
    blocks, remainder = divmod(PLAN["n"], PLAN["block"])
    require(not remainder, "incomplete block")
    jobs = ((s, i) for s in OUTAGES for i in range(blocks))
    totals, counts = {}, {}
    for label, rows in execute(block, jobs):
        for rule, row in rows.items():
            t = totals.setdefault((label, rule), Counter())
            t["peak_wh"] = max(t["peak_wh"], row["peak_wh"])
            for k in ("attempts", "restored"):
                t[k] += row[k]
            for m in MODES:
                counts.setdefault((label, rule, m), Counter()).update(row[m])
    results = {}
    for s in OUTAGES:
        results[s] = {}
        for rule in PLAN["rules"]:
            cells = {m: dict(counts[s, rule, m]) for m in MODES}
            results[s][rule] = dict(**totals[s, rule], **report(cells, s))
    return dict(plan=PLAN, tail=TAIL, module_peak_kwh=per_module, results=results)
