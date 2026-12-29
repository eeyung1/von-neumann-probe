"""Six-generation binary tree. Positions 2 and 3 are the founder's children."""

from bisect import bisect_left
from functools import cache
from itertools import accumulate
from math import comb, fsum
from random import Random

DEPTH = 6
SLOTS = 2 ** (DEPTH + 1) - 2
TARGET = 50
PROFILES = {
    "uniform": (0.98,) * SLOTS,
    "early": (0.999,) * 6 + (0.98,) * 120,
    "hybrid": (0.9995,) * 4 + (0.995,) * 122,
}


def distribution(yields):
    """Return P(K=k) for preassigned breadth-first slots, founder excluded."""
    if len(yields) != SLOTS or not all(0 <= x <= 1 for x in yields):
        raise ValueError("Supply 126 slot probabilities")

    def subtree(v):
        if v >= 2**DEPTH:
            return [0.0, 1.0]
        result = [1.0]
        for child in (2 * v, 2 * v + 1):
            y = yields[child - 2]
            branch = [y * p for p in subtree(child)]
            branch[0] += 1 - y
            row = [0.0] * (len(branch) + len(result) - 1)
            for i, a in enumerate(result):
                for j, b in enumerate(branch):
                    row[i + j] += a * b
            result = row
        return result

    return subtree(1)


def majority(p):
    return fsum(comb(5, k) * p**k * (1 - p)**(5 - k) for k in range(3, 6))


def mission(yields, outage):
    """Carry over V3's five-bank bound as a sensitivity assumption only."""
    if not 0 <= outage <= 1 or min(yields) <= 0:
        raise ValueError("Check outage probability and positive yield floors")
    d = distribution(yields)
    enough = fsum(d[TARGET:])
    per_attempt = 2_000_000 * majority(0.0001) + 44e-6
    risk = min(1.0, fsum(per_attempt / y for y in yields))
    survive = (1 - outage)**DEPTH
    lower = max(0.0, enough - risk)
    return dict(mean_g6=fsum(k * p for k, p in enumerate(d)), all_64=d[-1],
                zero=d[0], at_least_50=enough, defect_ceiling=risk,
                nominal_lower=lower, outage_survival=survive,
                with_outages=enough * survive, conditional_lower=lower * survive,
                unconditional_lower=max(0.0, enough * survive - risk),
                max_outage_for_95=1 - (0.95 / lower)**(1 / DEPTH) if lower >= .95 else None)


@cache
def _cdf(n):
    row = list(accumulate(comb(n, k) * .995**k * .005**(n - k) for k in range(n + 1)))
    row[-1] = 1.0
    return row


def hybrid_mc(trials, seed):
    """Independent count-based check of the hybrid P(K>=50) with no outages.

    Failure in any of the first four slots precludes 50 survivors.
    Conditional on those successes two G2 children already exist.
    """
    draw = Random(seed).random
    hits = 0
    for _ in range(trials):
        if draw() > .9995**4:
            continue
        n = 2 + bisect_left(_cdf(2), draw())
        for _ in range(3, DEPTH + 1):
            n = bisect_left(_cdf(2 * n), draw())
        hits += n >= TARGET
    return dict(trials=trials, hits=hits, estimate=hits / trials)
