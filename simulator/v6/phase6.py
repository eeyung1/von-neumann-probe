"""Train once, lock the policy, then check frozen synthetic mission populations."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json

import numpy as np
from scipy.special import betaincinv

from benchmarks.__main__ import compare
from simulator.v5.estimates import lower, paired
from .adaptive import P5, STRATEGIES, evaluate, observations
from .capacity import P6, ROOT, alternatives, layouts, primitive_draws
from .lineage import P3, PHASE, PLAN, sample
from .logistics import Case, P4

LOCK = ROOT/"phase6-lock.json"
REFERENCE = ROOT/"phase6.json"
BASELINE = next(s for s in STRATEGIES if s.name == "target")


def manifest():
    """Record the exact executable inputs to the selection and confirmation."""
    repo = ROOT.parents[1]
    files = [*sorted((repo/"simulator/v6").glob("*.py")),
             *sorted(ROOT.glob("*plan.json")), ROOT/"requirements.txt",
             ROOT/"PHASE6_PROTOCOL.md", repo/"simulator/v5/estimates.py",
             repo/"simulator/v5/core.py", repo/"simulator/v5/anchors.py"]
    return {str(f.relative_to(repo)): sha256(f.read_bytes()).hexdigest() for f in files}


def menu():
    configs = {}
    for layout in layouts():
        if layout.reservation()["feasible"]:
            for risk in P6["risk_cutoffs"] if layout.hot else [1.]:
                configs[f"{layout.name}_risk{risk:g}"] = (layout, risk)
    return configs


def counts(row):
    return Counter({k: int(v.sum()) for k, v in row.items()})


def block_run(job):
    label, seed, block, size, selected = job
    config = P6["scenarios"][label]
    regime = P5["regimes"][config["regime"]]
    case = Case(config["copy"], config["scale"], 1., 2.5)
    data = sample(seed, block, size, regime["rho"])
    inputs = observations(data, seed, block, case, regime)
    draws = primitive_draws(seed, block, size, P6["history"])
    result = {}
    options = menu()
    if selected == "mechanism":
        options = {name: (d, r) for name, (d, r) in options.items()
                   if d.hot == 1 and r in (0.05, 1.)}
    elif selected is not None:
        options = {selected: options[selected]}
        baseline = evaluate(BASELINE, inputs, case)
        result["phase5"] = counts(baseline)
    for layout in dict.fromkeys(d for d, _ in options.values()):
        cutoffs = {risk: name for name, (d, risk) in options.items() if d == layout}
        for risk, row in alternatives(layout, inputs, case, draws, regime["backup_outage"],
                                      config["common_fraction"], cutoffs):
            result[cutoffs[risk]] = counts(row)
            if selected not in (None, "mechanism"):
                a, b = row["joint"], baseline["joint"]
                result["pairs"] = Counter(wins=int(np.count_nonzero(a & ~b)),
                                          losses=int(np.count_nonzero(b & ~a)))
    return label, result


def aggregate(execute, selected=None):
    stage = "selection" if selected is None else "validation"
    if selected == "mechanism":
        stage = selected
    seed, n = P6[stage+"_seed"], P6[stage+"_n"]
    size = P6["block"]
    seeds = [v for config in (P6, P5, P4, P3, PHASE, PLAN) for k, v in config.items()
             if k.endswith("seed")]
    if len(seeds) != len(set(seeds)) or min(n, size, P6["history"]) < 1:
        raise ValueError("positive samples and disjoint seeds required")
    totals = {k: {} for k in P6["scenarios"]}
    jobs = ((label, seed, i, min(n-start, size), selected) for label in totals
            for i, start in enumerate(range(0, n, size)))
    for label, rows in execute(block_run, jobs):
        for key, row in rows.items():
            totals[label].setdefault(key, Counter()).update(row)
    for rows in totals.values():
        for name, row in rows.items():
            if name in ("phase5", "pairs"):
                continue
            if (row["short"]+row["bad"]-row["overlap"] != n-row["joint"] or
                    not 0 <= row["repeated"] <= row["bad"] or
                    not 0 <= row["g6_starts"] <= row["starts"] <= row["attempts"] <= 3*n):
                raise RuntimeError("mission ledger does not balance")
            row["forecast_mean"] = row.pop("forecast_numerator")/(n*(P6["history"]+2))
            row["loss"] = n-row["joint"]+P3["repeat_penalty"]*row["repeated"]
            row["startup_kwh"] = row["attempts"]*P6["standby"]["start_kw"]*P6["standby"]["start_h"]
    return {k: {name: dict(v) for name, v in rows.items()} for k, rows in totals.items()}


def select(totals):
    scores = {}
    for name, (d, risk) in menu().items():
        losses = [r[name]["loss"] for r in totals.values()]
        scores[name] = dict(worst=max(losses), total=sum(losses), cutoff=risk,
                            kg=d.cost("kg"), kwh=d.cost("kwh"))
    def rank(k):
        r = scores[k]
        return r["worst"], r["total"], r["kg"], r["kwh"], k
    return min(scores, key=rank), scores


def fit(execute=map):
    results = aggregate(execute)
    choice, scores = select(results)
    return dict(files=manifest(), selected=choice, scores=scores, training=results,
                reservations={d.name: d.reservation() for d in layouts()})


def audit_limit(k, n, alpha):
    exact = float(betaincinv(k, n-k+1, alpha)) if k else 0.
    if abs(exact-lower(k, n, alpha)) > 1e-9:
        raise RuntimeError("independent interval calculations disagree")
    return exact


def summarize(rows, selected, n, alpha):
    a, b, pairs = rows[selected], rows["phase5"], rows["pairs"]
    wins, losses = pairs["wins"], pairs["losses"]
    if wins-losses != a["joint"]-b["joint"]:
        raise RuntimeError("paired totals disagree")
    bound = audit_limit(a["joint"], n, alpha)
    diff = paired(wins, losses, n, alpha)
    check = audit_limit(wins, n, alpha)+audit_limit(n-losses, n, alpha)-1
    if abs(check-diff["lower_difference"]) > 1e-9:
        raise RuntimeError("paired lower bound mismatch")
    return dict(policy=dict(a), phase5=dict(b), rate=a["joint"]/n, lower=bound,
                paired=diff, target_met=bound >= P6["target"], improved=check > 0)


def validate(lock, execute=map):
    if manifest() != lock["files"]:
        raise ValueError("implementation differs from the pre-validation lock")
    selected = lock["selected"]
    if select(lock["training"]) != (selected, lock["scores"]):
        raise ValueError("selection does not match the training record")
    totals = aggregate(execute, selected)
    n = P6["validation_n"]
    alpha = P6["alpha"]/(3*len(totals))
    results = {k: summarize(v, selected, n, alpha) for k, v in totals.items()}
    passed = all(v["target_met"] for v in results.values())
    return dict(selected=selected, n_per_scenario=n, alpha=alpha, results=results,
                all_targets_met=passed, mechanisms=aggregate(execute, "mechanism"), replacement=passed and all(
                    v["improved"] for v in results.values()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("select", "validate", "check"))
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    def run(execute):
        if args.action == "select":
            return fit(execute)
        lock = json.loads(LOCK.read_text())
        if args.action == "validate":
            return validate(lock, execute)
        compare(fit(execute), lock)
        compare(validate(lock, execute), json.loads(REFERENCE.read_text()))
        print("PASS  Phase 6 selection and independent synthetic check reproduced.")
    if args.workers == 1:
        result = run(map)
    else:
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            result = run(pool.map)
    if result is not None:
        print(json.dumps(result, sort_keys=True, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
