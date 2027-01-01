"""Post-hoc fixed G1 comparisons on the existing combined-stress holdout."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import json

from benchmarks.__main__ import compare
from research.v6.phase10.audit.polytope import OUTAGES, score
from research.v6.phase10.verify_evidence import require
from simulator.v6.phase7.stress import bounds
from simulator.v6.phase13.control import BUDGET, PLAN
from simulator.v6.phase13.study import FIXED, MODES, RESULTS, Policy, batches, evaluate, files

OUTPUT = RESULTS.with_name("crossover.json")
UNITS = range(BUDGET//max(PLAN["costs_wh"]), BUDGET//min(PLAN["costs_wh"])+1)
TAIL = .05/(4*len(MODES)*len(OUTAGES)*len(UNITS))


def summary(cells, label):
    n, p = PLAN["test_n"], OUTAGES[label]
    lower, negative_upper = {}, {}
    for mode, row in cells.items():
        require(row["both"]-row["one"] == row["wins"]-row["losses"], "pair mismatch")
        win, loss = (bounds(row[k], n, TAIL) for k in ("wins", "losses"))
        lower[mode] = win["lower"]-loss["upper"]
        negative_upper[mode] = loss["lower"]-win["upper"]
    rates = {k: score({m: row[k]/n for m, row in cells.items()}, p) for k in ("one", "both")}
    return dict(**rates, lower=score(lower, p), upper=-score(negative_upper, p))


def simulate(job):
    units, label = job
    # Only integer purchasing power affects these fixed rules.
    cost = BUDGET//units
    require(BUDGET//cost == units, "unreachable number of units")
    cells = {m: Counter() for m in MODES}
    policy = Policy(**PLAN["profiles"]["combined"])
    for inputs, case, events in batches(label, PLAN["test_seed"], PLAN["test_n"]):
        one, both = (evaluate(inputs, case, policy, events, cost, **FIXED[key])[0]
                     for key in ("g1_one", "g1_both"))
        for m, row in cells.items():
            row.update(one=int(one[m].sum()), both=int(both[m].sum()),
                       wins=int((both[m] & ~one[m]).sum()), losses=int((one[m] & ~both[m]).sum()))
    return str(units), label, dict(counts={m: dict(c) for m, c in cells.items()}, **summary(cells, label))


def run(execute):
    pilot = json.loads(RESULTS.read_text())
    require(pilot["files"] == files(), "pilot inputs changed")
    rows = {str(u): {} for u in UNITS}
    for key, label, row in execute(simulate, ((u, s) for u in UNITS for s in OUTAGES)):
        rows[key][label] = row
    for cost in PLAN["costs_wh"]:
        for label, original in pilot["results"][f"combined_{cost}"].items():
            cells = rows[str(BUDGET//cost)][label]["counts"]
            for arm in ("one", "both"):
                saved = original["rules"]["g1_"+arm]["counts"]
                require(all(cells[m][arm] == saved[m]["ok"] for m in MODES), "endpoint mismatch")
    return dict(tail=TAIL, results=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("run", "check"))
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        output = run(pool.map)
    if args.action == "check":
        compare(output, json.loads(OUTPUT.read_text()))
        print("PASS  Reserve crossover reproduced.")
    else:
        print(json.dumps(output, indent=2, allow_nan=False))
