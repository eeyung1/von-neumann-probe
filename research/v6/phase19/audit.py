"""Cross-check every reported endpoint via beta quantiles and an eight-state LP."""
from itertools import product
import json
from math import isclose

import numpy as np
from scipy.optimize import linprog
from scipy.stats import beta

from research.v6.phase10.screen import BACKUP
from research.v6.phase18.audit import simple_weights
from .grid import COUNTS, OLD, REPORT, TAIL, grid, require, table

MODES = ("two", "one", "mixed", "island")


def lp(x, backup, design, coverage):
    primary, spare, common = np.array(list(product((0, 1), repeat=3))).T
    d, coupling, q = design
    t = .98-q
    up = np.array([x["two"], x["one"]*(1-t)**2+x["mixed"]*t*(2-t), t*t*x["island"]])
    down = np.array([x["two"], x["one"], 0.])
    outages = primary+spare
    risk = d+coupling*(common-d)
    recovered = coverage*up+(1-coverage)*down
    cost = (1-risk)*up[outages]+risk*recovered[outages]
    fit = linprog(cost, A_eq=[np.ones(8), spare, common], b_eq=[1., backup, d],
                  A_ub=[primary, primary*(backup-spare)], b_ub=[.02, 0.], method="highs")
    require(fit.success, "LP failure")
    return float(fit.fun)


def verify(data):
    require(TAIL == .05/1320 and set(data["counts"]) == set(BACKUP), "incomplete family")
    require(REPORT.read_text() == "\n".join(table(data))+"\n", "CSV differs")
    surfaces = {}
    for s, rules in data["counts"].items():
        require(set(rules) == {"control", "production", "local"}, "rule set")
        for rule, rows in rules.items():
            require(len(rows) == 11, "missing stratum")
            cells = {}
            for key, (counts, wins, losses) in rows.items():
                n = 2000000 if key == "none" else 400000
                cells[key] = {}
                for m, k, w, l, ref in zip(MODES, counts, wins, losses, rules["control"][key][0], strict=True):
                    require(0 <= w <= k <= n-l and l >= 0 and k-ref == w-l, "matched counts")
                    cells[key][m] = np.array([k/n, beta.ppf(TAIL, k, n-k+1) if k else 0,
                                              beta.isf(TAIL, k+1, n-k) if k < n else 1])
            for scenario, (f, rho, recovery, slow) in OLD["workshop"].items():
                zero, single = simple_weights(f, rho)
                values = {}
                for m in MODES:
                    one = sum(p*((1-slow)*cells[f"1h_G{i}"][m]+slow*cells[f"20h_G{i}"][m])
                              for i, p in enumerate(single, 1))
                    values[m] = zero*cells["none"][m]+recovery*one
                surfaces[s, rule, scenario] = values
    checked = 0
    for s, rule, w, c, coverage, row in grid(data):
        x = surfaces[s, rule, w]
        for i, field in enumerate(("rate", "lower", "upper")):
            value = lp({m: x[m][i] for m in MODES}, BACKUP[s], OLD["clearance"][c], coverage)
            require(isclose(value, row[field], rel_tol=0., abs_tol=1e-10), "LP discrepancy")
        status = "pass" if row["lower"] >= .95 else "below" if row["upper"] < .95 else "inconclusive"
        require(status == row["status"], "decision mismatch")
        checked += 1
    require(checked == 1050, "incomplete grid")
    return checked


if __name__ == "__main__":
    print("Verified", verify(json.loads(COUNTS.read_text())), "cases including LP and exact tails.")
