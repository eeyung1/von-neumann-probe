"""Check locked sampling inputs and independently reconstruct every Phase 20 surface."""
from collections import Counter
import json
from math import isclose
import re

import numpy as np
from scipy.stats import beta

from research.v6.phase10.screen import BACKUP, lower_bound
from research.v6.phase18.audit import simple_weights
from .study import COUNTS, REPORT, STRESS, TAIL, grid, require, table

LOCK = "f1d2277979c586c256e2ce66fe24e0ad52f2d8a617c0396c9a0febc1af1a64f4"
MODES = ("two", "one", "mixed", "island")
RATES = ("1.0", "0.875", "0.75", "0.625", "0.5", "0.25", "0.0")


def intervals(rows):
    expected = {"none"} | {f"{h}h_G{i}" for h in (1, 20) for i in range(1, 6)}
    require(set(rows) == expected, "missing boundary")
    cells = {}
    for key, counts in rows.items():
        n = 2000000 if key == "none" else 400000
        cells[key] = {}
        for m, k in zip(MODES, counts, strict=True):
            require(type(k) is int and 0 <= k <= n, "count outside stratum")
            cells[key][m] = np.array([k/n, beta.ppf(.05/3080, k, n-k+1) if k else 0.,
                                      beta.isf(.05/3080, k+1, n-k) if k < n else 1.])
    return cells


def verify(data):
    require(data["lock"] == LOCK and TAIL == .05/3080, "protocol digest or tail")
    require(tuple(data["modes"]) == MODES and set(data["counts"]) == set(BACKUP), "scenarios")
    traces = data["trace"]
    require(set(traces) == set(BACKUP) and len(set(traces.values())) == 5 and
            all(re.fullmatch("[0-9a-f]{64}", t) for t in traces.values()), "ordered digests")
    values = {}
    for s, responses in data["counts"].items():
        require(set(responses) == set(RATES), "response levels")
        for r, rows in responses.items():
            cells = intervals(rows)
            for w, (f, rho, recovery, slow) in STRESS["workshop"].items():
                zero, single = simple_weights(f, rho)
                x = {}
                for m in MODES:
                    reset = sum(p*((1-slow)*cells[f"1h_G{i}"][m]+slow*cells[f"20h_G{i}"][m])
                                for i, p in enumerate(single, 1))
                    x[m] = zero*cells["none"][m]+recovery*reset
                values[s, r, w] = x

    require(REPORT.read_text() == "\n".join(table(data))+"\n", "grid changed")
    checked = {}
    for s, r, w, c, row in grid(data):
        x = values[s, r, w]
        for i, field in enumerate(("rate", "lower", "upper")):
            oracle = lower_bound(BACKUP[s], {m: x[m][i] for m in MODES}, *STRESS["clearance"][c])
            require(isclose(oracle, row[field], abs_tol=1e-10, rel_tol=0.), "LP discrepancy")
        status = "pass" if row["lower"] >= .95 else "below" if row["upper"] < .95 else "inconclusive"
        require(status == row["status"] and row["lower"] <= row["rate"] <= row["upper"], "decision")
        checked[s, r, w, c] = row
    require(len(checked) == 1470, "incomplete grid")
    return checked


if __name__ == "__main__":
    results = verify(json.loads(COUNTS.read_text()))
    for response in RATES:
        rows = {k: v for k, v in results.items() if k[1] == response}
        worst = min(rows, key=lambda k: rows[k]["lower"])
        print(response, dict(Counter(x["status"] for x in rows.values())), worst, rows[worst])
    print("Verified 1,470 cases and 4,410 LP evaluations.")
