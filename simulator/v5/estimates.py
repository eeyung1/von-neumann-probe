"""One-sided exact binomial limits and discrete resource summaries."""
from functools import cache
from math import exp, fsum, lgamma, log, log1p


@cache
def lower(k, n, alpha):
    """Invert Pr[Binomial(n,p) >= k] by bisection on p <= k/n.

    The successive probability ratio decreases along this tail. Starting at k
    avoids the underflow that starting at zero causes in million-mission runs.
    """
    if not 0 <= k <= n or n < 1 or not 0 < alpha < .5:
        raise ValueError("invalid count or tail probability")
    if not k:
        return 0.0
    if k == n:
        return alpha ** (1/n)
    log_coef = lgamma(n+1) - lgamma(k+1) - lgamma(n-k+1)
    lo, hi = 0.0, k / n
    for _ in range(55):
        p = (lo + hi) / 2
        term = exp(log_coef + k * log(p) + (n-k) * log1p(-p))
        total = term
        odds = p / (1-p)
        for j in range(k, n):
            if total >= alpha or term <= 1e-20:
                break
            term *= (n-j) / (j+1) * odds
            total += term
        if total >= alpha:
            hi = p
        else:
            lo = p
    return lo


def paired(wins, losses, n, alpha):
    if min(wins, losses) < 0 or wins + losses > n:
        raise ValueError("invalid discordant pair counts")
    w = lower(wins, n, alpha)
    l = 1 - lower(n-losses, n, alpha)
    return dict(wins=wins, losses=losses, ties=n-wins-losses,
                difference=(wins-losses)/n, lower_win=w, upper_loss=l, lower_difference=w-l)


def resource(hist):
    """Mean, maximum and worst 5% with fractional mass at the cutoff."""
    n = sum(hist.values())
    remaining = n / 20
    tail = 0
    for value in sorted(hist, reverse=True):
        weight = min(remaining, hist[value])
        tail += value * weight
        remaining -= weight
        if remaining <= 0:
            break
    return dict(mean=fsum(x * w for x, w in hist.items()) / n,
                maximum=max(hist), worst_5_mean=min(float(max(hist)), tail * 20 / n))


def frontier(rows):
    def objectives(r):
        return (-r["J"], r["mass_kg"]["mean"], r["energy_kwh"]["mean"],
                r["elapsed_h"]["mean"], r["attempted"])
    def dominates(a, b):
        return a != b and all(x <= y for x, y in zip(a, b))
    return [r["hardware"] + "/" + r["policy"] for r in rows
            if not any(dominates(objectives(s), objectives(r)) for s in rows)]
