"""Compare dependence assumptions without drawing new confirmation missions."""
import argparse
import json
from pathlib import Path

from benchmarks.__main__ import compare
from simulator.v6.phase7.stress import bounds, decision
from ..audit.polytope import OUTAGES
from ..verify_evidence import read, require
from .model import CASES, MODES, solve

HERE = Path(__file__).resolve().parent
RESULT = HERE/"results.json"
FIELDS = ("rate", "lower", "upper")


def evaluate(p, cells, case, fraction=1.):
    values = {f: solve(p, [{m: group[m][f] for m in MODES} for group in cells],
                       case, fraction) for f in FIELDS}
    status = decision(values["lower"], values["upper"], .95)
    return dict(**values, status=status)


def crossing(p, rates):
    # The feasible set contains the independent coupling for each outage law.
    # Thus the minimum is nonincreasing in the adverse fraction.
    def score(f):
        return solve(p, [rates, rates], "relocation", f)
    if score(0.) < .95:
        return None
    if score(1.) >= .95:
        return 1.
    lo, hi = 0., 1.
    for _ in range(36):
        mid = (lo+hi)/2
        if score(mid) >= .95:
            lo = mid
        else:
            hi = mid
    return round(lo, 8)


def groups(total, high):
    cells = []
    for is_high in (False, True):
        n = high["n"] if is_high else 1_000_000-high["n"]
        require(0 < n < 1_000_000, "empty quality group")
        row = {}
        for m in MODES:
            k = high[m] if is_high else total[m]["successes"]-high[m]
            require(0 <= k <= n, "invalid quality count")
            row[m] = bounds(k, n, .05/80)
        cells.append(row)
    return cells


def report():
    old = json.loads((HERE.parents[1]/"phase9/results.json").read_text())
    pilot = json.loads((HERE/"pilot.json").read_text())
    require((pilot["seed"], pilot["n"], pilot["cutoff"]) == (60901, 1000000, 1.3),
            "unexpected pilot inputs")
    archived = read("confirmation-results.json")
    result = {}
    for name, p in OUTAGES.items():
        row = archived["scenarios"][name]
        pooled = row["conditional"]
        table = {c: evaluate(p, [pooled, pooled], c) for c in ("baseline", "pair", "relocation")}
        for field in FIELDS:
            require(abs(table["baseline"][field]-row["mission"][field]) < 1e-10,
                    "Phase 10 baseline mismatch")
        table["sweep"] = [dict(fraction=f, **evaluate(p, [pooled, pooled], "relocation", f))
                          for f in (.01, .05, .10, .25, .50)]
        table["relocation_limit"] = {f: crossing(p, {m: pooled[m][f] for m in MODES})
                                     for f in FIELDS}
        cells = groups(old["scenarios"][name]["conditional"], pilot["high_loss"][name])
        stratified = {c: evaluate(p, cells, c) for c in CASES}
        result[name] = dict(phase10_counts=table, phase9_quality=stratified)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    data = report()
    if parser.parse_args().check:
        compare(data, json.loads(RESULT.read_text()))
        print("PASS  Shared outages, quality and module sensitivities reproduced.")
    else:
        print(json.dumps(data, indent=2, allow_nan=False))
