"""Forward policy improvement by paired mission rollouts and disjoint evaluation."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from research.v6.phase10.audit.polytope import OUTAGES, score
from research.v6.phase10.verify_evidence import require
from ..capacity import ROOT
from ..phase7.stress import bounds, decision
from ..phase8.emergency import MODES
from ..phase11.study import inputs_for
from ..phase11.workshops import Policy, draws
from ..phase12.study import RESULTS as PREVIOUS, files as previous_files
from .control import ACTIONS, BUDGET, DIR, MULT, PLAN
from .engine import evaluate

RESULTS = DIR/"results.json"
FIXED = {"eager": {}, "prepaid_1": dict(prepaid=1), "prepaid_2": dict(prepaid=2),
         "g1_one": dict(probe=(0, "one")), "g1_both": dict(probe=(0, "both"))}
RULES = (*FIXED, "adaptive")


def files():
    require(previous_files() == json.loads(PREVIOUS.read_text())["files"], "Phase 12 changed")
    seeds = PLAN["train_seeds"]+[PLAN["test_seed"]]
    require(len(seeds) == len(set(seeds)) == 6 and min(seeds) > 61202, "invalid streams")
    require(PLAN["budget_wh"] == BUDGET, "founder budget mismatch")
    paths = [*Path(__file__).parent.glob("*.py"), DIR/"plan.json", PREVIOUS,
             ROOT/"phase10/isolation/check.py"]
    return {str(f.relative_to(ROOT.parents[1])): sha256(f.read_bytes()).hexdigest()
            for f in sorted(paths)}


def batches(label, seed, n):
    step = PLAN["block"]
    for i, start in enumerate(range(0, n, step)):
        size = min(n-start, step)
        inputs, case = inputs_for(seed, label, i, size)
        yield inputs, case, draws(seed, i, size)


def select(hist, p):
    choices = defaultdict(list)
    for key, data in sorted(hist.items()):
        if data["n"] < PLAN["min_examples"]:
            continue
        # Same conditional sample size per action. Resolve exact ties in
        # menu order, favoring immediate commissioning without reserves.
        values = {a: score({m: data[a, m]/data["n"] for m in MODES}, p) for a in ACTIONS}
        chosen = max(values, key=values.get)
        if chosen != "eager":
            choices[chosen].append(key)
    return dict(choices)


def train(label, policy, cost):
    tables = {}
    for g, seed in enumerate(PLAN["train_seeds"]):
        hist = defaultdict(Counter)
        for inputs, case, events in batches(label, seed, PLAN["train_n_per_boundary"]):
            for action in ACTIONS:
                outcome, keys, _ = evaluate(inputs, case, policy, events, cost,
                                            tables=tables, probe=(g, action))
                if action == "eager":
                    original = keys[g]
                    states, indices, counts = np.unique(original, return_inverse=True, return_counts=True)
                    for key, n in zip(states, counts, strict=True):
                        hist[int(key)]["n"] += int(n)
                require(np.array_equal(keys[g], original), "pre-decision state changed")
                for m in MODES:
                    totals = np.bincount(indices, outcome[m])
                    for key, successes in zip(states, totals, strict=True):
                        hist[int(key)][action, m] += int(successes)
        tables[g] = select(hist, OUTAGES[label])
    return tables


def assess(label, policy, cost, tables):
    counts = defaultdict(Counter)
    stats = defaultdict(Counter)
    args = dict(FIXED, adaptive=dict(tables=tables))
    for inputs, case, events in batches(label, PLAN["test_seed"], PLAN["test_n"]):
        for name, options in args.items():
            joint, _, metrics = evaluate(inputs, case, policy, events, cost, **options)
            if name == "eager":
                reference = joint
            spent = metrics["spent_wh"]
            require(np.all(spent == cost*(metrics["attempts"]+MULT*metrics["reserves"])),
                    "activation ledger mismatch")
            stats[name].update({k: int(v.sum()) for k, v in metrics.items()})
            stats[name]["peak_wh"] = max(stats[name]["peak_wh"], int(spent.max()))
            for m in MODES:
                counts[name, m].update(ok=int(joint[m].sum()),
                                       wins=int((joint[m] & ~reference[m]).sum()),
                                       losses=int((~joint[m] & reference[m]).sum()))
    return counts, stats


def run_job(args):
    label, profile, cost, tail = args
    policy = Policy(**PLAN["profiles"][profile])
    tables = train(label, policy, cost)
    counts, stats = assess(label, policy, cost, tables)
    rules = {}
    for name in RULES:
        cells = {m: dict(counts[name, m]) for m in MODES}
        for m, row in cells.items():
            require(row["ok"]-counts["eager", m]["ok"] == row["wins"]-row["losses"], "pair totals")
        intervals = {m: bounds(v["ok"], PLAN["test_n"], tail) for m, v in cells.items()}
        mission = {f: score({m: intervals[m][f] for m in MODES}, OUTAGES[label])
                   for f in ("rate", "lower", "upper")}
        mission["status"] = decision(mission["lower"], mission["upper"], .95)
        rules[name] = dict(mission=mission, counts=cells, totals=dict(stats[name]))
    return f"{profile}_{cost}", label, dict(actions=[tables[g] for g in range(5)], rules=rules)


def run(execute=map):
    lock = files()
    profiles, costs = PLAN["profiles"], PLAN["costs_wh"]
    tail = PLAN["alpha"]/(2*len(RULES)*len(OUTAGES)*len(MODES)*len(profiles)*len(costs))
    jobs = ((label, name, cost, tail) for cost in costs for name in profiles for label in OUTAGES)
    results = {}
    for key, label, row in execute(run_job, jobs):
        results.setdefault(key, {})[label] = row
    return dict(plan=PLAN, files=lock, tail=tail, results=results)
