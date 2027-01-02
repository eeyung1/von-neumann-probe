"""Recompute endpoints by beta quantiles and an independent eight-state LP."""
import json
from math import isclose

from scipy.stats import beta

from research.v6.phase10.screen import BACKUP, lower_bound
from research.v6.phase10.verify_evidence import require
from simulator.v6.phase15.study import RESULTS

MODES = ("two", "one", "mixed", "island")


def endpoints(k, n):
    tail = .05/216
    return dict(rate=k/n, lower=beta.ppf(tail, k, n-k+1) if k else 0.,
                upper=beta.isf(tail, k+1, n-k) if k < n else 1.)


def recompute(label, cells, h, r, field):
    p = .999**5
    q = 5*.001*.999**4*r
    values = {m: p*cells[0][m][field]+q*cells[h][m][field] for m in MODES}
    return float(lower_bound(BACKUP[label], values, .01, .01, .003))


def threshold(label, cells, h):
    # Nonnegative mass is added at every vertex as r increases.
    def passes(r):
        return recompute(label, cells, h, r, "lower") >= .95
    if passes(0.):
        return 0.
    if not passes(1.):
        return None
    lo, hi = 0., 1.
    for _ in range(32):
        mid = (lo+hi)/2
        if passes(mid):
            hi = mid
        else:
            lo = mid
    return hi


def audit(data):
    require(data["tail"] == .05/216 and data["plan"]["n"] == 1000000, "unexpected protocol")
    require(set(data["results"]) == set(BACKUP), "missing scenario")
    report = {}
    for label, routes in data["results"].items():
        report[label] = {}
        for name, row in routes.items():
            cells = {int(h): {m: endpoints(k, 1000000) for m, k in x["counts"].items()}
                     for h, x in row["strata"].items()}
            rules = {"permanent": (0, 0.)}
            rules.update({f"{h}h_{r:g}": (h, r) for h in (1, 20) for r in (.9, .99, 1.)})
            require(set(row["mission"]) == set(rules), "missing recovery rule")
            for key, (h, r) in rules.items():
                result = row["mission"][key]
                for field in ("rate", "lower", "upper"):
                    estimate = recompute(label, cells, h, r, field)
                    require(isclose(result[field], estimate, abs_tol=1e-10, rel_tol=0), "LP mismatch")
                status = ("pass" if result["lower"] >= .95 else
                          "below" if result["upper"] < .95 else "inconclusive")
                require(status == result["status"], "decision mismatch")
            report[label][name] = {str(h): threshold(label, cells, h) for h in (1, 20)}
    return report


if __name__ == "__main__":
    print(json.dumps(audit(json.loads(RESULTS.read_text())), indent=2, allow_nan=False))
