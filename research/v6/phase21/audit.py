"""Reconstruct primary and adverse restart bounds from the Phase 21 counts."""
from collections import Counter
import json
from math import isclose
import re

import numpy as np
from scipy.stats import beta

from research.v6.phase10.screen import BACKUP, lower_bound
from research.v6.phase18.audit import simple_weights
from .study import ARMS, COUNTS, REPORT, STRESS, TAIL, grid, require, table

LOCK = "46daaf111fe7227b5ceacda30562fb0aec6a002099f274223f3c479bcf2b53ad"
MODES = ("two", "one", "mixed", "island")


def endpoints(counts):
    keys = {"none"} | {f"{h}h_G{i}" for h in (1, 20) for i in range(1, 6)}
    require(set(counts) == keys, "missing stratum")
    cells = {}
    for k, row in counts.items():
        n = 1000000 if k == "none" else 200000
        require(len(row) == 4 and all(type(v) is int and 0 <= v <= n for v in row), "invalid counts")
        x = np.array(row)
        low = np.where(x == 0, 0., beta.ppf(.05/5280, x, n-x+1))
        high = np.where(x == n, 1., beta.isf(.05/5280, x+1, n-x))
        cells[k] = np.array([x/n, low, high])
    return cells


def independent(s, rows):
    cells = endpoints(rows)
    for c, design in STRESS["clearance"].items():
        def lp(vector):
            return lower_bound(BACKUP[s], dict(zip(MODES, vector, strict=True)), *design)

        minimum = {k: lp(x[1]) for k, x in cells.items()}
        for w, (f, rho, recovery, slow) in STRESS["workshop"].items():
            zero, single = simple_weights(f, rho)
            total = zero*cells["none"]
            floor = zero*minimum["none"]
            for i, p in enumerate(single, 1):
                for h, share in ((1, 1-slow), (20, slow)):
                    key = f"{h}h_G{i}"
                    mass = recovery*share
                    total += p*mass*cells[key]
                    # At worst, the assigned group exhausts all potential failures.
                    floor += p*(mass-min(mass, 1-minimum[key]))
            yield w, c, dict(rate=lp(total[0]), lower=lp(total[1]), upper=lp(total[2]), adverse=floor)


def verify(data):
    require(data["lock"] == LOCK and TAIL == .05/5280, "lock or tail")
    require(tuple(data["modes"]) == MODES and set(data["counts"]) == set(BACKUP), "scenarios")
    traces = data["trace"]
    require(set(traces) == set(BACKUP) and len(set(traces.values())) == 5 and
            all(re.fullmatch("[0-9a-f]{64}", t) for t in traces.values()), "outcome digests")
    require(REPORT.read_text() == "\n".join(table(data))+"\n", "CSV mismatch")
    actual = dict(grid(data))
    require(len(actual) == 2520, "incomplete grid")
    for s in BACKUP:
        for name, price in ARMS:
            rows = data["counts"][s][price][name]
            for w, c, expected in independent(s, rows):
                row = actual[s, name, price, w, c]
                for field, x in expected.items():
                    require(isclose(x, row[field], abs_tol=1e-10, rel_tol=0.), "LP mismatch")
                status = "pass" if expected["lower"] >= .95 else (
                    "below" if expected["upper"] < .95 else "inconclusive")
                require(status == row["status"] and 0 <= row["adverse"] <= row["lower"]+1e-12,
                        "inconsistent decision or adverse bound")
    return actual


def mixture_limit(results, field):
    """Post hoc certificate for an exogenous mixture of full and G2-miss missions."""
    cap = 1.
    for (s, name, price, w, c), row in results.items():
        if name != "full":
            continue
        good = row[field]
        weak = results[s, "miss_G2", price, w, c][field]
        require(good >= .95, "full response already misses target")
        if weak < .95:
            cap = min(cap, (good-.95)/(good-weak))
    return cap


if __name__ == "__main__":
    results = verify(json.loads(COUNTS.read_text()))
    for arm in ARMS:
        group = {k: v for k, v in results.items() if k[1:3] == arm}
        worst = min(group, key=lambda k: group[k]["lower"])
        print(arm, dict(Counter(x["status"] for x in group.values())), worst, group[worst])
    print("Verified 2,520 cases with 11,520 LP evaluations.")
    for field in ("lower", "adverse"):
        print(field, "sufficient G2-miss share limit", mixture_limit(results, field))
