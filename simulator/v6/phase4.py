"""Finite adversarial stress screen and separate paired recheck for V6 phase 4."""
import argparse
from collections import Counter
from itertools import product
import json

import numpy as np

from benchmarks.__main__ import compare
from .lineage import P3, PHASE, PLAN, ROOT, Policy, sample
from .logistics import P4, Case, compare_schedules, couple, simulate
from .phase2 import interval, record

CONTROLS = ("three_ABC", "binary_ABC", "adaptive_AB")
TARGET = "adaptive_ABC"


def cases():
    return [Case(*args) for args in product(P4["copy_probability"], P4["transfer_scale"],
                                           P4["return_fraction"], P4["service_hours"])]


def evaluate(data, case, choice):
    coupled = couple(data, case.copy, choice)
    three, adaptive = compare_schedules(coupled, case, "ABC")
    _, two = compare_schedules(coupled, case, "AB")
    _, binary = simulate(Policy("binary", "ABC").hardware, coupled, case)
    return {TARGET: adaptive, "three_ABC": three, "binary_ABC": binary, "adaptive_AB": two}


def experiment(grid, seed, n, check=False):
    scores = {c.name: {p: Counter() for p in (TARGET, *CONTROLS)} for c in grid}
    pairs = {c.name: {f"{p}_{m}": Counter() for p in CONTROLS
                      for m in ("joint", "repeated")} for c in grid}
    for block, start in enumerate(range(0, n, P4["block"])):
        size = min(P4["block"], n-start)
        data = sample(seed, block, size, P4["rho"])
        choice = np.random.default_rng([seed, block, 3]).random(size)
        for c in grid:
            results = evaluate(data, c, choice)
            for policy, stats in results.items():
                scores[c.name][policy].update({k: a.sum().item() for k, a in stats.items()
                                              if check or k in ("joint", "repeated", "binary")})
            if check:
                for p, m in product(CONTROLS, ("joint", "repeated")):
                    record(pairs[c.name], f"{p}_{m}", results[TARGET][m], results[p][m])
    summary = {}
    for name, rows in scores.items():
        summary[name] = {}
        for policy, counts in rows.items():
            if check and counts["requests"] != sum(counts[k] for k in
                    ("moved", "no_spare", "resource_denied", "late_denied")):
                raise RuntimeError("transport counts do not balance")
            loss = n-counts["joint"] + P3["repeat_penalty"]*counts["repeated"]
            summary[name][policy] = dict(counts, loss=loss)
    if not check:
        return summary, {}
    alpha = P4["alpha"]/(4*len(grid)*len(CONTROLS)*2)
    return summary, {k: {m: interval(v, n, alpha) for m, v in row.items()}
                     for k, row in pairs.items()}


def worst_cells(scores):
    return {p: min(scores, key=lambda name: (-scores[name][p]["loss"], name))
            for p in (TARGET, *CONTROLS)}


def run():
    from .audit4 import audit
    seeds = [v for config in (P4, P3, PHASE, PLAN) for k, v in config.items()
             if k.endswith("seed")]
    if len(seeds) != len(set(seeds)) or min(P4[k] for k in
            ("screen_n", "check_n", "audit_n", "block")) <= 0:
        raise ValueError("use positive sample sizes and separate seeds")
    grid = cases()
    screen, _ = experiment(grid, P4["screen_seed"], P4["screen_n"])
    worst = worst_cells(screen)
    selected = [c for c in grid if c.name in worst.values() or
                (c.scale == min(P4["transfer_scale"]) and c.back == 1 and c.service == 0)]
    check, pairs = experiment(selected, P4["check_seed"], P4["check_n"], True)
    return dict(plan=P4, parent=P3, routing=PHASE, pilot=PLAN,
                screen=screen, worst=worst, check=check, paired=pairs, audit=audit())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    report = run()
    if args.check:
        compare(report, json.loads((ROOT / "phase4.json").read_text()))
        print("PASS  V6 phase 4 reproduced.")
    else:
        print(json.dumps(report, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
