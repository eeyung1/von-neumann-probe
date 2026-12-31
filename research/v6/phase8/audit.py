"""Cross-check the locked two-module result without importing the simulator."""
import json
from pathlib import Path

import numpy as np
from scipy.stats import binom

HERE = Path(__file__).resolve().parent
OUTAGE = dict(nominal=0., degraded=.15, severe=.4, common=.4, expensive=.4)


def require(ok, label):
    if not ok:
        raise ValueError(label)


def interval(row, k, n):
    alpha = .05/90
    require(row["rate"] == k/n, "rate")
    require(abs(binom.sf(k-1, n, row["lower"])-alpha) < 1e-8 if k else row["lower"] == 0,
            "lower tail")
    require(abs(binom.cdf(k, n, row["upper"])-alpha) < 1e-8 if k < n else row["upper"] == 1,
            "upper tail")


def decision(lo, hi):
    if lo >= .95:
        return "pass"
    return "below" if hi < .95 else "inconclusive"


def check_surface(result, p):
    # The selected cutoff is zero for every history. Only the ON arm contributes.
    # Mix mutually exclusive availability states for two independent modules
    # conditional on a surviving shared controller.
    r, c, loss = np.meshgrid(np.linspace(0, .02, 41), np.linspace(0, 1, 31),
                             np.linspace(0, .05, 21))
    both = (1-c)*(1-p)*(1-r)+c*(1-np.maximum(p, r))
    single = (1-c)*(p*(1-r)+r*(1-p))+c*abs(p-r)
    neither = 1-both-single
    none = loss+(1-loss)*.02**2
    one = (1-loss)*2*.98*.02
    two = (1-loss)*.98**2
    for field, worst in result["worst"].items():
        x = {mode: row["on"][field] for mode, row in result["conditional"].items()}
        surface = (both*x["two"] + single*(none*x["one"]+(one+two)*x["mixed"])
                   + neither*two*x["island"])
        require(abs(surface.min()-worst["value"]) < 1e-12, "grid minimum")
        pos = np.unravel_index(surface.argmin(), surface.shape)
        require(surface[pos] >= 0 and surface.max() <= 1, "invalid probability")
    w = result["worst"]
    require(decision(w["lower"]["value"], w["upper"]["value"]) == result["stress_status"],
            "stress decision")


def audit():
    report, plan, lock = (json.loads((HERE/name).read_text())
                          for name in ("results.json", "plan.json", "lock.json"))
    require(plan == report["plan"] and report["alpha"] == .05/90, "trial plan")
    require(report["selected"] == lock["selected"] == lock["scores"][0], "selection")
    choice = report["selected"]
    require((choice["modules"], choice["cutoff"]) == (2, 0), "unexpected policy")
    require(set(report["scenarios"]) == set(OUTAGE), "scenario set")
    direct = robust = True
    for key, result in report["scenarios"].items():
        row = result["direct"]
        interval(row, row["joint"], 1000000)
        require(row["triggers"] == 1000000 and row["binary"] <= row["triggers"], "trigger")
        require(0 <= row["repeated"] <= row["bad"] <= 1000000-row["joint"], "defects")
        require(decision(row["lower"], row["upper"]) == row["status"], "direct decision")
        for mode in ("two", "one", "mixed", "island"):
            for action in ("off", "on"):
                cell = result["conditional"][mode][action]
                interval(cell, cell["successes"], 250000)
        check_surface(result, OUTAGE[key])
        direct &= row["status"] == "pass"
        robust &= result["stress_status"] == "pass"
    require(report["direct_pass"] == direct and report["robust_pass"] == (direct and robust),
            "overall decision")


if __name__ == "__main__":
    audit()
    print("PASS  Phase 8 tails, counts, grid minima and decisions.")
