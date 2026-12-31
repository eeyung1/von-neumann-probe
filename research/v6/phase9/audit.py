"""Check the stress analysis using a joint probability table and SciPy HiGHS."""
from itertools import product
from pathlib import Path
import json

import numpy as np
from scipy.optimize import linprog
from scipy.stats import binom

HERE = Path(__file__).resolve().parent
OUTAGES = dict(nominal=0., degraded=.15, severe=.4, common=.4, expensive=.4)


def minimum(p, x, weight):
    # Eight cells encode primary outage, backup outage, and emergency shutdown.
    primary, backup, shutdown = np.array(list(product((0, 1), repeat=3))).T
    one = x["one"]
    up = np.array([x["two"], (.02**2)*one+(1-.02**2)*x["mixed"], .98**2*x["island"]])
    down = np.array([x["two"], one, 0.])
    cost = ((1-weight)*(.95*up+.05*down))[primary+backup]
    cost += weight*np.where(shutdown, down[primary+backup], up[primary+backup])
    # P(primary and backup down) >= p P(primary down). The upper bound is automatic.
    fit = linprog(cost, A_ub=[primary, primary*(p-backup)], b_ub=[.02, 0.],
                  A_eq=[np.ones(8), backup, shutdown], b_eq=[1., p, .05], method="highs")
    if not fit.success:
        raise ValueError(fit.message)
    return fit.fun


def close(a, b):
    if abs(a-b) > 1e-9:
        raise ValueError(f"{a} != {b}")


def audit():
    data = json.loads((HERE/"results.json").read_text())
    if set(data["scenarios"]) != set(OUTAGES) or data["plan"] != json.loads((HERE/"plan.json").read_text()):
        raise ValueError("study changed")
    close(data["tail"], .05/40)
    for name, p in OUTAGES.items():
        row = data["scenarios"][name]
        for cell in row["conditional"].values():
            k, n = cell["successes"], 1000000
            close(k/n, cell["rate"])
            close(binom.sf(k-1, n, cell["lower"]), .05/40)
            close(binom.cdf(k, n, cell["upper"]), .05/40)
        for field in ("rate", "lower", "upper"):
            x = {key: cell[field] for key, cell in row["conditional"].items()}
            base = minimum(p, x, 0.)
            close(base, row["baseline"][field])
            for point in row["dependence"]:
                close(minimum(p, x, point["weight"]), point[field])
            for point in row["blackout"]:
                close(base*(1-point["probability"]), point[field])
            for key in ("dependence", "blackout"):
                limit = row[key+"_limit"][field]
                if limit is None:
                    if base >= .95:
                        raise ValueError("unexpected null limit")
                    continue
                score = minimum(p, x, limit) if key == "dependence" else base*(1-limit)
                if limit < 1:
                    close(score, .95)
                elif score < .95:
                    raise ValueError("invalid full tolerance")
        for item in [row["baseline"], *row["dependence"], *row["blackout"]]:
            status = "pass" if item["lower"] >= .95 else "below" if item["upper"] < .95 else "inconclusive"
            if item["status"] != status:
                raise ValueError("wrong decision")
    print("PASS  Phase 9 joint-state optimization, exact tails, limits and decisions.")


if __name__ == "__main__":
    audit()
