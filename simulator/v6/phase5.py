"""Paired synthetic stress study. Run from the repository root with --check."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import json

import numpy as np
from numpy.polynomial import Polynomial

from benchmarks.__main__ import compare
from .adaptive import P5, STRATEGIES, observations, evaluate
from .lineage import P3, PHASE, PLAN, ROOT, sample
from .logistics import Case, P4
from .phase2 import interval, record

PAIRS = (("target", "phase4"), ("dynamic", "two_AB"), ("dynamic", "two_ABC"),
         ("target", "dynamic"), ("fixed_two", "fixed_one"))
METRICS = ("joint", "repeated")


def grid():
    return {f"{r}_q{q:g}_x{x:g}_h{h:g}": (r, Case(q, x, 1, h))
            for r, q, x, h in product(P5["regimes"], P5["copy"], P5["scale"], P5["service"])}


def block_run(args):
    label, regime, case, seed, block, size, check = args
    data = sample(seed, block, size, regime["rho"])
    inputs = observations(data, seed, block, case, regime)
    totals, pairs, results = {}, {}, {}
    for s in STRATEGIES:
        row = evaluate(s, inputs, case)
        totals[s.name] = {k: int(v.sum()) for k, v in row.items() if check or k in METRICS}
        results[s.name] = {k: row[k] for k in METRICS}
    if check:
        for (a, b), metric in product(PAIRS, METRICS):
            key = f"{a}_vs_{b}_{metric}"
            pairs[key] = Counter()
            record(pairs, key, results[a][metric], results[b][metric])
    return label, totals, pairs


def stage(cells, execute, check):
    seed = P5["check_seed" if check else "screen_seed"]
    size = P5["block"]
    scores = {k: {s.name: Counter() for s in STRATEGIES} for k in cells}
    pairs = {k: {} for k in cells}
    n = {k: (P5["primary_n"] if k == P5["primary"] else P5["check_n"])
         if check else P5["screen_n"] for k in cells}
    jobs = ((key, P5["regimes"][r], case, seed, i, min(size, n[key]-start), check)
            for key, (r, case) in cells.items()
            for i, start in enumerate(range(0, n[key], size)))
    for key, totals, contrasts in execute(block_run, jobs):
        for name, counts in totals.items():
            scores[key][name].update(counts)
        for label, counts in contrasts.items():
            pairs[key].setdefault(label, Counter()).update(counts)
    alpha = P5["alpha"]/(4*len(cells)*len(PAIRS)*len(METRICS))
    report = {}
    for k, rows in scores.items():
        policies = {}
        for name, c in rows.items():
            if c["joint"]+c["repeated"] > n[k]:
                raise RuntimeError("inconsistent mission counts")
            loss = n[k]-c["joint"]+P3["repeat_penalty"]*c["repeated"]
            policies[name] = dict(c, loss=loss)
        report[k] = dict(n=n[k], scores=policies)
        if check:
            report[k]["paired"] = {p: interval(v, n[k], alpha) for p, v in pairs[k].items()}
            for (a, b), metric in product(PAIRS, METRICS):
                c = pairs[k][f"{a}_vs_{b}_{metric}"]
                if c["wins"]-c["losses"] != rows[a][metric]-rows[b][metric]:
                    raise RuntimeError("discordant counts disagree")
    return report


def worst_cells(screen):
    """Largest loss first, then lexicographically smallest scenario name."""
    return {s.name: min(screen, key=lambda k: (-screen[k]["scores"][s.name]["loss"], k))
            for s in STRATEGIES}


def outage_block(args):
    block, size, case = args
    seed = P5["outage_seed"]
    regime = P5["regimes"]["nominal"]
    data = sample(seed, block, size, regime["rho"])
    inputs = observations(data, seed, block, case, regime)
    policies = {s.name: s for s in STRATEGIES}
    old = evaluate(policies["phase4"], inputs, case)["joint"]
    result = {}
    for h in product((0, 1), repeat=3):
        available = np.broadcast_to(np.array(h) == 0, (size, 3))
        forced = (*inputs[:2], available, inputs[3])
        new = evaluate(policies["target"], forced, case)["joint"]
        key = "".join(map(str, h))
        result[key] = Counter(target=int(new.sum()), phase4=int(old.sum()))
        record(result, key, new, old)
    return result


def outage_curves(rows):
    x = Polynomial([0., 1.])
    curves = {}
    for metric in ("difference", "lower", "upper"):
        poly = sum(row[metric] * x**h.count("1") * (1-x)**h.count("0")
                   for h, row in rows.items())
        # Algebraic cancellation may leave sub-ulp quadratic/cubic terms.
        # Remove numerical noise before forming a companion matrix.
        poly = poly.trim(tol=1e-14)
        roots = [float(r.real) for r in poly.roots()
                 if abs(r.imag) < 1e-9 and 0 <= r.real <= 1]
        if any(abs(poly(x0)) > 1e-10 for x0 in roots):
            raise RuntimeError("outage curve root failed substitution")
        curves[metric] = dict(coefficients=poly.coef.tolist(), roots=roots)
    return curves


def sensitivity(execute, case):
    n, size = P5["outage_n"], P5["block"]
    jobs = ((i, min(n-start, size), case) for i, start in enumerate(range(0, n, size)))
    totals = {}
    for block in execute(outage_block, jobs):
        for key, c in block.items():
            totals.setdefault(key, Counter()).update(c)
    rows = {k: dict(target=c["target"], phase4=c["phase4"],
                    **interval(c, n, P5["alpha"]/(4*len(totals)))) for k, c in totals.items()}
    return dict(histories=rows, curves=outage_curves(rows))


def run(execute=map):
    seeds = [v for cfg in (PLAN, PHASE, P3, P4, P5) for k, v in cfg.items()
             if k.endswith("seed")]
    if len(seeds) != len(set(seeds)) or min(P5[k] for k in
            ("screen_n", "primary_n", "check_n", "outage_n", "block")) < 1:
        raise ValueError("fresh seeds and positive sample sizes required")
    cells = grid()
    screen = stage(cells, execute, False)
    worst = worst_cells(screen)
    primary = cells[P5["primary"]][1]
    selected = {k: (r, c) for k, (r, c) in cells.items() if k in worst.values() or
                (c.service == primary.service and c.scale == primary.scale
                 and (r == "nominal" or c.copy == primary.copy))}
    return dict(plan=P5, logistics=P4, lineage=P3, routing=PHASE, pilot=PLAN,
                screen=screen, worst=worst, check=stage(selected, execute, True),
                sensitivity=sensitivity(execute, primary))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    if args.workers == 1:
        data = run()
    else:
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            data = run(pool.map)
    if args.check:
        compare(data, json.loads((ROOT/"phase5.json").read_text()))
        print("PASS  V6 phase 5 reproduced.")
    else:
        print(json.dumps(data, sort_keys=True, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
