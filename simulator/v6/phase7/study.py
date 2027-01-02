"""Separate, locked samples for direct confirmation and conditional sensitivity."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from ..capacity import FOUNDER, P6, ROOT, Layout, alternatives, primitive_draws
from ..lineage import P3, PHASE, PLAN, sample
from ..logistics import P4, Case
from ..phase6 import LOCK, P5, counts, manifest, menu, observations, summarize
from .stress import bounds, decision, stress_report, trigger

DIR = ROOT/"phase7"
PLAN7 = json.loads((DIR/"plan.json").read_text())
LOCK7 = DIR/"lock.json"
REFERENCE = DIR/"results.json"


def freeze():
    old = manifest()
    if old != json.loads(LOCK.read_text())["files"]:
        raise ValueError("Phase 6 model changed")
    extra = [*sorted(Path(__file__).parent.glob("*.py")), LOCK, DIR/"plan.json", DIR/"PROTOCOL.md"]
    old.update({str(f.relative_to(ROOT.parents[1])): sha256(f.read_bytes()).hexdigest()
                for f in extra})
    layout, cutoff = menu()[PLAN7["policy"]]
    if (layout, cutoff) != (Layout(1, 0), .05) or menu()[PLAN7["baseline"]] != (layout, 1.):
        raise ValueError("invalid policy")
    if P6["history"] != 40 or len(P6["scenarios"]) != 5:
        raise ValueError("unexpected history or population")
    seeds = [v for cfg in (PLAN, PHASE, P3, P4, P5, P6, PLAN7)
             for k, v in cfg.items() if k.endswith("seed")]
    if len(set(seeds)) != len(seeds) or min(PLAN7[k] for k in
            ("confirmation_n", "stress_n", "block")) <= 0:
        raise ValueError("invalid trial plan")
    return dict(files=old, policy=PLAN7["policy"], reservation=layout.reservation(),
                baseline=PLAN7["baseline"], tails=12*len(P6["scenarios"]))


def block_run(job):
    stage, name, seed, index, size = job
    config = P6["scenarios"][name]
    regime = P5["regimes"][config["regime"]]
    case = Case(config["copy"], config["scale"], 1., 2.5)
    data = sample(seed, index, size, regime["rho"])
    inputs = observations(data, seed, index, case, regime)
    history, actual = primitive_draws(seed, index, size, P6["history"])
    p = regime["backup_outage"]
    layout, cutoff = menu()[PLAN7["policy"]]

    def outcomes(cutoffs):
        return dict(alternatives(layout, inputs, case, (history, actual),
                                 p, config["common_fraction"], cutoffs))

    if stage == "confirmation":
        pair = outcomes((cutoff, 1.))
        a, b = pair[cutoff], pair[1.]
        wins = int((a["joint"] & ~b["joint"]).sum())
        losses = int((b["joint"] & ~a["joint"]).sum())
        return name, dict(candidate=counts(a), phase5=counts(b),
                          pairs=Counter(wins=wins, losses=losses))
    if stage != "stress":
        raise ValueError(stage)
    # Dispatch both potential G6 capacities, even where p=0. Changing the
    # physical availability directly leaves the history and G4/G5 intact.
    return name, dict(conditional=conditional_counts(inputs, case, actual, p,
                                                     config["common_fraction"]))


def conditional_counts(inputs, case, actual, p, fraction):
    from ..adaptive import simulate
    from ..capacity import Dispatch, Provisioned, availability
    layout = Layout(1, 0)
    policy = Provisioned(layout.name, "dynamic", 2, True, True, layout)
    delays, attempts = availability(layout, actual, p, fraction)
    out = Counter()
    for state, delay in (("one", np.inf), ("two", 0.)):
        delays[:, 2] = delay
        dispatch = Dispatch(delays, attempts)
        first, three = simulate(policy, False, inputs, case, station_rule=dispatch)
        other, binary = simulate(policy, True, inputs, case, station_rule=dispatch)
        if not np.array_equal(first, other):
            raise RuntimeError("inconsistent first decisions")
        # The OFF arm still obeys the energy constraint. ON cannot force
        # binary after a failed founder inspection.
        for on, key in ((False, "off"), (True, "on")):
            choose = first.all(axis=1) & (on or not case.fits(FOUNDER))
            out[f"{key}_{state}"] = int(np.where(choose, binary["joint"], three["joint"]).sum())
    return out


def aggregate(stage, execute):
    seed, n, block = (PLAN7[k] for k in (stage+"_seed", stage+"_n", "block"))
    totals = {name: {} for name in P6["scenarios"]}
    jobs = ((stage, name, seed, i, min(n-offset, block)) for name in totals
            for i, offset in enumerate(range(0, n, block)))
    for name, rows in execute(block_run, jobs):
        for key, row in rows.items():
            totals[name].setdefault(key, Counter()).update(row)
    return totals


def run(execute=map):
    lock = json.loads(LOCK7.read_text())
    if freeze() != lock:
        raise ValueError("Phase 7 freeze mismatch")
    direct = aggregate("confirmation", execute)
    stress = aggregate("stress", execute)
    n, m = PLAN7["confirmation_n"], PLAN7["stress_n"]
    alpha, target = PLAN7["family_alpha"]/lock["tails"], PLAN7["target"]
    results = {}
    for name, row in direct.items():
        reg = P6["scenarios"][name]["regime"]
        p = P5["regimes"][reg]["backup_outage"]
        for key in ("candidate", "phase5"):
            v = row[key]
            if (v["short"]+v["bad"]-v["overlap"] != n-v["joint"] or
                    not 0 <= v["repeated"] <= v["bad"] or v["attempts"]):
                raise RuntimeError("inconsistent mission counts")
            v["forecast_mean"] = v.pop("forecast_numerator")/(n*(P6["history"]+2))
        report = summarize(row, "candidate", n, alpha)
        report.update(bounds(row["candidate"]["joint"], n, alpha))
        report["status"] = decision(report["lower"], report["upper"], target)
        report["expected_trigger"] = trigger(p)
        sensitivity = stress_report(stress[name]["conditional"], m, p, PLAN7, alpha)
        worst = sensitivity["combined"]
        sensitivity["status"] = decision(worst["lower"]["lower"], worst["upper"]["upper"], target)
        results[name] = dict(direct=report, stress=sensitivity)
    primary = all(r["direct"]["target_met"] for r in results.values())
    robust = primary and all(r["stress"]["status"] == "pass" for r in results.values())
    return dict(plan=PLAN7, alpha=alpha, results=results, direct_pass=primary,
                robust_pass=robust, replace=robust and all(
                    r["direct"]["improved"] for r in results.values()))
