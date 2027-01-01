"""Verify the archived confirmation without importing the simulator or drawing samples."""
from hashlib import sha256
from itertools import combinations
import json
from math import isclose
from pathlib import Path

from scipy.optimize import brentq
from scipy.stats import binom

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SOURCE = "738705871f8e4d61dab9751cca7a87e4c1eadd90"
DIGESTS = {
    "confirmation-lock.json": "63d9b13ea5f199c17fd82d8896c126f022514197e233872bf90c37b1d2597859",
    "confirmation-results.json": "3c8976452d19c7cef1ddc885352985b971b819d01f228bd839826b1a47c432af",
}
BACKUP = dict(nominal=0., degraded=.15, severe=.4, common=.4, expensive=.4)
N, TAIL, TARGET = 2_000_000, .05/40, .95
CANDIDATE = (.01, .01, .003)


def require(ok, label):
    if not ok:
        raise ValueError(label)


def read(name):
    raw = (HERE/"evidence"/name).read_bytes()
    require(sha256(raw).hexdigest() == DIGESTS[name], name + " digest mismatch")
    return json.loads(raw)


def check_inputs(lock):
    require(lock["source_commit"] == SOURCE and len(lock["files"]) == 142, "source mismatch")
    for name, digest in lock["files"].items():
        require(sha256((ROOT/name).read_bytes()).hexdigest() == digest, "input changed: " + name)


def interval(k):
    """Invert binomial tails directly, independently of the beta quantile code."""
    require(type(k) is int and 0 <= k <= N, "invalid conditional count")
    lo = brentq(lambda t: binom.sf(k-1, N, t)-TAIL, 0., k/N, xtol=1e-15) if k else 0.
    hi = brentq(lambda t: binom.cdf(k, N, t)-TAIL, k/N, 1., xtol=1e-15) if k < N else 1.
    return dict(rate=k/N, lower=lo, upper=hi)


def vertices(p, d):
    """Intersect the polygon boundaries and both shutdown-allocation break lines."""
    # Each line is a*r + b*z = c for primary outage r and joint regular outage z.
    lines = [(1, 0, 0), (1, 0, .02), (-p, 1, 0), (0, 1, p), (-1, 1, 0),
             (0, 1, d), (1, -1, d-p)]
    for (a, b, c), (e, f, g) in combinations(lines, 2):
        det = a*f-b*e
        if det:
            r, z = (c*f-b*g)/det, (a*g-c*e)/det
            if -1e-12 <= r <= .02+1e-12 and p*r-1e-12 <= z <= min(p, r)+1e-12:
                yield r, z


def minimum(x, p, d, lam, q):
    """Solve the eight-state LP by allocating shutdowns to the costliest states."""
    u = .98-q
    mixed = x["one"] + u*(2-u)*(x["mixed"]-x["one"])
    available = (u*u*x["island"], mixed, x["two"])
    penalty = (available[0], mixed-x["one"], 0.)
    require(penalty[0] >= penalty[1] >= 0, "unsupported loss ordering")

    def score(r, z):
        mass = (z, p+r-2*z, 1-p-r+z)
        dependent = (min(z, d), min(mass[1], max(0., d-z)), max(0., d-p-r+z))
        require(abs(sum(dependent)-d) < 1e-12, "shutdown mass mismatch")
        return sum(m*s-((1-lam)*d*m+lam*h)*loss
                   for m, s, h, loss in zip(mass, available, dependent, penalty, strict=True))

    return min(score(r, z) for r, z in vertices(p, d))


def compare(actual, archived, label):
    for field, value in actual.items():
        require(isclose(value, archived[field], abs_tol=1e-12, rel_tol=0),
                f"{label} {field} mismatch")


def verify(data):
    require(set(data["scenarios"]) == set(BACKUP), "scenario set mismatch")
    scores, lower = {}, {}
    for name, p in BACKUP.items():
        row = data["scenarios"][name]
        states = row["conditional"]
        require(set(states) == {"two", "one", "mixed", "island"}, name + " service states")
        cells = {k: interval(v["successes"]) for k, v in states.items()}
        for k, v in cells.items():
            compare(v, states[k], name + "/" + k)
        lower[name] = {k: v["lower"] for k, v in cells.items()}
        scores[name] = {f: minimum({k: v[f] for k, v in cells.items()}, p, *CANDIDATE)
                        for f in ("rate", "lower", "upper")}
        compare(scores[name], row["mission"], name)
        require(row["passed"] is (scores[name]["lower"] >= TARGET), name + " decision")
    require(data["passed"] is all(v["lower"] >= TARGET for v in scores.values()), "overall decision")
    return scores, lower


def audit():
    lock, data = read("confirmation-lock.json"), read("confirmation-results.json")
    for record in (lock, data):
        require(record["n"] == N and record["seed"] == 61003
                and tuple(record["candidate"]) == CANDIDATE, "protocol mismatch")
    check_inputs(lock)
    return verify(data)


def sensitivity(lower):
    """Exploratory comparisons only. Reuse the same lower surfaces."""
    for args in (CANDIDATE, (.03, .01, .003), (.01, .05, .003),
                 (.01, .01, .01), (.03, .05, .01), (.05, 0., 0.)):
        values = {k: minimum(lower[k], p, *args) for k, p in BACKUP.items()}
        yield args, min(values.values()), sum(v >= TARGET for v in values.values())


if __name__ == "__main__":
    scores, lower = audit()
    for name, row in scores.items():
        print(f"{name:10} {row['rate']:.6%}  [{row['lower']:.6%}, {row['upper']:.6%}]")
    print("Verified archived counts, 40 tails, mission bounds and decisions. No new draws.")
    print("Exploratory (d, lambda, q), minimum lower bound, scenarios passing")
    for args, bound, passed in sensitivity(lower):
        print(args, f"{bound:.6%}", passed)
