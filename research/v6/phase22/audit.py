"""Independent beta tails, closed-form restart weights and clearance LPs."""
from collections import Counter
import json
from math import isclose
import re

import numpy as np
from scipy.stats import beta

from research.v6.phase10.screen import BACKUP, lower_bound
from research.v6.phase18.audit import simple_weights
from .study import ARMS, COUNTS, REPORT, STRESS, TAIL, grid, require, table

LOCK = "dc7aa111a9eee7a5fc72198e8c485a20f22c27a1d8a92de182cdb4ac417a7c27"
MODES = ("two", "one", "mixed", "island")
RULES = ("control", "g2", "adaptive")


def endpoints(counts):
    keys = {"none"} | {f"{h}h_G{i}" for h in (1, 20) for i in range(1, 6)}
    require(set(counts) == keys, "missing stratum")
    cells = {}
    for k, row in counts.items():
        n = 1000000 if k == "none" else 200000
        require(len(row) == 4 and all(type(v) is int and 0 <= v <= n for v in row), "invalid counts")
        x = np.array(row)
        low = np.where(x == 0, 0., beta.ppf(.05/15840, x, n-x+1))
        high = np.where(x == n, 1., beta.isf(.05/15840, x+1, n-x))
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
                    floor += p*(mass-min(mass, 1-minimum[key]))
            yield w, c, dict(rate=lp(total[0]), lower=lp(total[1]), upper=lp(total[2]), adverse=floor)


def paired_check(data):
    require(data["no_shock_two"] == ["attempts", "accepted", "wins", "losses"], "pair labels")
    require(set(data["pairs"]) == set(RULES[1:]), "pair policies")
    for s in BACKUP:
        for name, price in ARMS:
            prior = data["counts"]["control"][s][price][name]["none"][0]
            previous = 0
            for policy in RULES[1:]:
                rows = data["counts"][policy][s][price][name]
                pairs = data["pairs"][policy][s]
                n, ok, win, lost = pairs[price][name]
                require(0 <= previous <= n <= 1000000 and 0 <= ok <= n and
                        0 <= win <= 1000000-prior and 0 <= lost <= prior and win+lost <= n, "pair range")
                require(win-lost == rows["none"][0]-prior, "pair difference")
                require(pairs["planned"][name][:2] == [n, ok], "terminal price leaked into decision")
                if policy == "g2":
                    require(lost == 0, "three original G2 children cannot already deliver 50")
                previous = n


def verify(data):
    require(data["lock"] == LOCK and TAIL == .05/15840, "lock or tail")
    require(tuple(data["modes"]) == MODES and set(data["counts"]) == set(RULES), "policies")
    traces = data["trace"]
    require(set(traces) == set(BACKUP) and len(set(traces.values())) == 5 and
            all(re.fullmatch("[0-9a-f]{64}", t) for t in traces.values()), "outcome digests")
    paired_check(data)
    require(REPORT.read_text() == "\n".join(table(data))+"\n", "CSV mismatch")
    actual = dict(grid(data))
    require(len(actual) == 7560, "incomplete grid")
    for policy in RULES:
        for s in BACKUP:
            for name, price in ARMS:
                rows = data["counts"][policy][s][price][name]
                for w, c, expected in independent(s, rows):
                    row = actual[policy, s, name, price, w, c]
                    for field, x in expected.items():
                        require(isclose(x, row[field], abs_tol=1e-10, rel_tol=0.), "LP mismatch")
                    status = "pass" if expected["lower"] >= .95 else (
                        "below" if expected["upper"] < .95 else "inconclusive")
                    require(status == row["status"] and 0 <= row["adverse"] <= row["lower"]+1e-12,
                            "inconsistent decision or adverse bound")
    return actual


if __name__ == "__main__":
    results = verify(json.loads(COUNTS.read_text()))
    for policy in RULES:
        group = {k: v for k, v in results.items() if k[0] == policy}
        worst = min(group, key=lambda k: group[k]["lower"])
        print(policy, dict(Counter(x["status"] for x in group.values())), worst, group[worst])
    print("Verified 7,560 cases and 34,560 LP evaluations.")
