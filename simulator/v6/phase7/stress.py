"""Integrate history bias and correlated terminal station losses analytically."""
from itertools import product
from math import fsum

from ..phase6 import audit_limit

STATES = ("off_one", "off_two", "on_one", "on_two")


def trigger(q):
    if not 0 <= q <= 1:
        raise ValueError("invalid history outage probability")
    return max(0., 1-(1-q)**40-40*q*(1-q)**39)


def weights(p, bias, primary, coupling):
    if not all(0 <= x <= 1 for x in (p, primary, coupling)) or not -1 <= bias <= 1:
        raise ValueError("invalid stress inputs")
    t = trigger(min(1., max(0., p+bias)))
    both = (1-coupling)*p*primary + coupling*min(p, primary)
    one = max(0., p+primary-2*both)
    two = max(0., 1-p-primary+both)
    # No G6 clearance is possible when neither station works.
    return ((1-t)*one, (1-t)*two, t*one, t*two)


def bounds(k, n, alpha):
    return dict(rate=k/n, lower=audit_limit(k, n, alpha),
                upper=1-audit_limit(n-k, n, alpha))


def point(conditional, p, bias, primary, coupling):
    w = weights(p, bias, primary, coupling)
    result = {key: fsum(v*conditional[state][key] for state, v in zip(STATES, w))
              for key in ("rate", "lower", "upper")}
    return dict(result, bias=bias, primary_outage=primary, coupling=coupling)


def envelope(conditional, p, bias, primary, coupling):
    # Split at the kink of min(p, primary). Minimize each surface separately.
    levels = set(primary)
    if min(primary) < p < max(primary):
        levels.add(p)
    points = [point(conditional, p, *args) for args in product(bias, sorted(levels), coupling)]
    return {key: min(points, key=lambda row: row[key]) for key in ("rate", "lower", "upper")}


def stress_report(counts, n, p, plan, alpha):
    cells = {s: dict(successes=counts[s], **bounds(counts[s], n, alpha)) for s in STATES}
    b, r, c = (plan[key] for key in ("bias", "primary_outage", "coupling"))
    return dict(conditional=cells, unperturbed=point(cells, p, 0., 0., 0.),
                bias_only=envelope(cells, p, b, [0.], [0.]),
                infrastructure_only=envelope(cells, p, [0.], r, c),
                combined=envelope(cells, p, b, r, c))


def decision(lower, upper, target):
    if lower >= target:
        return "pass"
    return "below" if upper < target else "inconclusive"
