"""Post-run cross-check using SciPy tails and direct grid evaluation only."""
from pathlib import Path
import json

import numpy as np
from scipy.stats import binom

ROOT = Path(__file__).resolve().parent
OUTAGES = {"nominal": 0., "degraded": .15, "severe": .4, "common": .4, "expensive": .4}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def tails(k, n, lo, hi, alpha):
    left = abs(binom.sf(k-1, n, lo)-alpha) < 1e-8 if k else lo == 0
    right = abs(binom.cdf(k, n, hi)-alpha) < 1e-8 if k < n else hi == 1
    require(left and right, "confidence endpoint mismatch")


def grid(stress, p, plan, family):
    # Alternative parameterization. Either only one uniform lies below its
    # threshold, or both station draws exceed their outage thresholds.
    biases = np.linspace(*plan["bias"], 81) if family != "infrastructure_only" else [0.]
    rates = np.linspace(*plan["primary_outage"], 31) if family != "bias_only" else [0.]
    shares = np.linspace(*plan["coupling"], 17) if family != "bias_only" else [0.]
    bias, r, c = np.meshgrid(biases, rates, shares)
    switch = binom.sf(1, 40, np.clip(p+bias, 0, 1))
    only_one = c*abs(p-r)+(1-c)*(r*(1-p)+p*(1-r))
    both_up = c*(1-np.maximum(r, p))+(1-c)*(1-r)*(1-p)
    for field in ("rate", "lower", "upper"):
        weighted = {}
        for state in ("one", "two"):
            off, on = (stress["conditional"][a+"_"+state][field] for a in ("off", "on"))
            weighted[state] = off+switch*(on-off)
        surface = only_one*weighted["one"]+both_up*weighted["two"]
        require(abs(surface.min()-stress[family][field][field]) < 1e-11,
                f"{family} minimum differs on audit grid")


def audit(report):
    plan = json.loads((ROOT/"plan.json").read_text())
    alpha = plan["family_alpha"]/60
    require(plan == report["plan"] and alpha == report["alpha"], "wrong plan")
    require(set(report["results"]) == set(OUTAGES), "scenario set changed")
    target = plan["target"]
    primary, robust, improved = True, True, True
    for name, result in report["results"].items():
        direct, stress = result["direct"], result["stress"]
        n = plan["confirmation_n"]
        a, b, pairs = direct["policy"], direct["phase5"], direct["paired"]
        for row in (a, b):
            require(row["joint"]+row["short"]+row["bad"]-row["overlap"] == n,
                    "mission totals disagree")
        require(a["joint"]-b["joint"] == pairs["wins"]-pairs["losses"], "pair mismatch")
        tails(a["joint"], n, direct["lower"], direct["upper"], alpha)
        wins, losses = pairs["wins"], pairs["losses"]
        if wins:
            require(abs(binom.sf(wins-1, n, pairs["lower_win"])-alpha) < 1e-8, "win tail")
        else:
            require(pairs["lower_win"] == 0, "win limit")
        require(abs(binom.cdf(losses, n, pairs["upper_loss"])-alpha) < 1e-8, "loss tail")
        require(abs(direct["expected_trigger"]-binom.sf(1, 40, OUTAGES[name])) < 1e-12,
                "forecast threshold")
        for cell in stress["conditional"].values():
            tails(cell["successes"], plan["stress_n"], cell["lower"], cell["upper"], alpha)
        for family in ("combined", "bias_only", "infrastructure_only"):
            grid(stress, OUTAGES[name], plan, family)
        primary &= direct["lower"] >= target
        robust &= stress["combined"]["lower"]["lower"] >= target
        improved &= pairs["lower_win"] > pairs["upper_loss"]
    require(report["direct_pass"] == primary and report["robust_pass"] == (primary and robust)
            and report["replace"] == (primary and robust and improved), "decision mismatch")


if __name__ == "__main__":
    audit(json.loads((ROOT/"results.json").read_text()))
    print("PASS  Phase 7 binomial tails, paired totals, grid minima and decisions.")
