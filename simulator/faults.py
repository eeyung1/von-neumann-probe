"""Two five-bit fault vectors. Measure simultaneous majorities, not unsafe releases."""

from collections import Counter
from math import fsum, log, log1p, ceil, sqrt
from random import Random
from statistics import mean, stdev

from .tree import majority

VECTORS = tuple(range(32))


def both(a, b):
    return min(a.bit_count(), b.bit_count()) >= 3


def target(a, b, p, rho):
    def mass(x):
        k = x.bit_count()
        return p**k * (1 - p)**(5 - k)
    return mass(a) * ((1 - rho) * mass(b) + rho * (a == b))


def proposal(a, b):
    return .8 / 1024 + .2 * (a == b) / 32


def enumerate_model(p, rho):
    q = majority(p)
    joint = fsum(target(a, b, p, rho) for a in VECTORS for b in VECTORS if both(a, b))
    split = fsum(target(a, b, p, rho) for a in VECTORS for b in VECTORS
                 if (a.bit_count() >= 3) != (b.bit_count() >= 3))
    needed = (.9995 - (1 - joint - split)) / split if split else None
    return dict(rho=rho, single=q, both=joint, split=split,
                analytic=q * q + rho * q * (1 - q),
                trials_for_one_95=ceil(log(.05) / log1p(-joint)),
                recovery_fraction_required=max(0, needed) if needed is not None else None)


def summarize(total, squares, n):
    estimate = total / n
    se = sqrt(max(0.0, squares / n - estimate**2) / (n - 1))
    return dict(estimate=estimate, se=se,
                ci95=[estimate - 1.96 * se, estimate + 1.96 * se])


def sample(p, rhos, n, seed):
    """Use common random numbers across rho. Non-events have weight zero."""
    rng = Random(seed)
    counts = Counter()
    for _ in range(n):
        a = rng.choice(VECTORS)
        b = a if rng.random() < .2 else rng.choice(VECTORS)
        if both(a, b):
            counts[a, b] += 1
    results = []
    for rho in rhos:
        weighted = [(count, target(a, b, p, rho) / proposal(a, b))
                    for (a, b), count in counts.items()]
        results.append(summarize(fsum(c * w for c, w in weighted),
                                 fsum(c * w * w for c, w in weighted), n))
    return results


def groups():
    """Aggregate identical event weights in insertion order. Q units are 1/5120."""
    bins = Counter()
    for a in VECTORS:
        for b in VECTORS:
            if both(a, b):
                key = (a.bit_count() + b.bit_count(), a == b)
                bins[key] += 4 + 32 * (a == b)
    return bins


def calibration(p, rhos, n, runs, seed):
    """Sample multinomial cell counts via conditional binomials (Python 3.12+)."""
    rng = Random(seed)
    bins = groups()
    weights = []
    for rho in rhos:
        row = []
        for k, same in bins:
            mass = (1 - rho) * p**k * (1 - p)**(10 - k)
            if same:
                mass += rho * p**(k // 2) * (1 - p)**(5 - k // 2)
            row.append(mass * 5120 / (4 + 32 * same))
        weights.append(row)
    truth = [enumerate_model(p, rho)["both"] for rho in rhos]
    values = [[] for _ in rhos]
    covered = [0] * len(rhos)
    for _ in range(runs):
        left, units, counts = n, 5120, []
        for size in bins.values():
            count = rng.binomialvariate(left, size / units)
            counts.append(count)
            left -= count
            units -= size
        # The remaining draws contribute zero. Keep n as the denominator.
        for i, row in enumerate(weights):
            s = summarize(fsum(c * w for c, w in zip(counts, row)),
                          fsum(c * w * w for c, w in zip(counts, row)), n)
            values[i].append(s["estimate"])
            lo, hi = s["ci95"]
            covered[i] += lo <= truth[i] <= hi
    return [dict(mean=mean(v), relative_bias=mean(v) / t - 1,
                 relative_sd=stdev(v) / t, coverage=h / runs)
            for v, t, h in zip(values, truth, covered)]
