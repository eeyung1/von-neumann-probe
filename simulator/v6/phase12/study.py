"""Train on eager trajectories, lock the action table, then pair fresh missions."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from research.v6.phase10.audit.polytope import DESIGN, OUTAGES, score
from research.v6.phase10.verify_evidence import require
from ..capacity import ROOT
from ..phase7.stress import bounds, decision
from ..phase8.emergency import MODES
from ..phase11.study import RESULTS as PREVIOUS, inputs_for, manifest
from ..phase11.workshops import Policy, draws
from .engine import evaluate

DIR = ROOT/"phase12"
PLAN = json.loads((DIR/"plan.json").read_text())
PROFILES = {k: Policy(**v) for k, v in PLAN["profiles"].items()}
RESULTS = DIR/"results.json"
RULES = ("eager", "threshold", "binary")


def files():
    require(manifest() == json.loads(PREVIOUS.read_text())["files"], "Phase 11 changed")
    require(len({61101, 61003, PLAN["train_seed"], PLAN["test_seed"]}) == 4, "seed overlap")
    paths = [*Path(__file__).parent.glob("*.py"), DIR/"plan.json", PREVIOUS]
    return {str(f.relative_to(ROOT.parents[1])): sha256(f.read_bytes()).hexdigest()
            for f in sorted(paths)}


def batches(label, stage):
    step = PLAN["block"]
    n = PLAN[stage+"_n"]
    seed = PLAN[stage+"_seed"]
    for i, start in enumerate(range(0, n, step)):
        size = min(step, n-start)
        inputs, case = inputs_for(seed, label, i, size)
        yield inputs, case, draws(seed, i, size)


def train(label, policy):
    hist = defaultdict(Counter)
    for inputs, case, events in batches(label, "train"):
        eager, keys, _, _, _ = evaluate(inputs, case, policy, events)
        states, index = np.unique(keys.ravel(), return_inverse=True)
        counts = np.bincount(index)
        totals = {m: np.bincount(index, np.tile(eager[m][0], len(keys))) for m in MODES}
        for i, key in enumerate(states):
            if key >= 0:
                hist[int(key)].update(dict(n=int(counts[i]), **{m: int(totals[m][i]) for m in MODES}))
    return hist


def veto_table(hist, p):
    # Feasible forecast law with primary up. Backup down with probability p.
    # In that case either emergency start can restore two-station service.
    d, _, q = DESIGN
    mixed = p*(1-d)*(1-(.02+q)**2)
    def forecast(row):
        return ((1-p)*row["two"]+mixed*row["mixed"]+(p-mixed)*row["one"])/row["n"]
    return {str(k): [r["n"], forecast(r)] for k, r in sorted(hist.items())
            if r["n"] >= PLAN["minimum_examples"] and forecast(r) < PLAN["threshold"]}


def compare_rules(label, policy, veto):
    cells = defaultdict(Counter)
    diag = Counter()
    for inputs, case, events in batches(label, "test"):
        eager, _, _, spent, binary = evaluate(inputs, case, policy, events)
        gated, _, held, paid, _ = evaluate(inputs, case, policy, events, veto)
        diag.update(eager_attempts=int(spent.sum()), threshold_attempts=int(paid.sum()),
                    held_missions=int((held > 0).sum()), held_boundaries=int(held.sum()))
        for rule, outcomes in zip(RULES, (eager, gated, binary), strict=True):
            for mode, (_, joint) in outcomes.items():
                base = eager[mode][1]
                if rule == "threshold":
                    require(not ((held == 0) & (joint != base)).any(), "unexplained change")
                cells[rule, mode].update(successes=int(joint.sum()), wins=int((joint & ~base).sum()),
                                         losses=int((base & ~joint).sum()))
    return diag, cells


def summarize(cells, p, n, tail):
    output = {}
    for rule in RULES:
        estimates, counts = {}, {}
        for m in MODES:
            cell = cells[rule, m]
            k = cell["successes"]
            require(k-cells["eager", m]["successes"] == cell["wins"]-cell["losses"], "pair mismatch")
            counts[m] = dict(cell)
            estimates[m] = bounds(k, n, tail)
        mission = {f: score({m: estimates[m][f] for m in MODES}, p)
                   for f in ("rate", "lower", "upper")}
        mission["status"] = decision(mission["lower"], mission["upper"], .95)
        output[rule] = dict(conditional=counts, mission=mission)
    return output


def run_job(args):
    label, name, tail = args
    policy = PROFILES[name]
    p = OUTAGES[label]
    table = veto_table(train(label, policy), p)
    diag, cells = compare_rules(label, policy, np.array(list(table), dtype=int))
    return label, name, dict(veto=table, diagnostics=dict(diag),
                             rules=summarize(cells, p, PLAN["test_n"], tail))


def run(execute=map):
    lock = files()
    tail = PLAN["alpha"]/(2*len(OUTAGES)*len(PROFILES)*len(RULES)*len(MODES))
    jobs = ((label, name, tail) for label in OUTAGES for name in PROFILES)
    profiles = {k: {} for k in PROFILES}
    for label, name, data in execute(run_job, jobs):
        profiles[name][label] = data
    return dict(plan=PLAN, files=lock, tail=tail, profiles=profiles)
