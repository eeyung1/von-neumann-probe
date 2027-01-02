"""Exact lower envelopes for fixed-marginal dependence and extra blackouts."""
from math import fsum

from ..phase7.stress import decision
from ..phase8.emergency import E, MODES, PLAN7, corners, station_mix

FIELDS = ("rate", "lower", "upper")


def penalties(x):
    f = E["failure"]
    zero = (1-f)**2*x["island"]
    one = (1-f*f)*(x["mixed"]-x["one"])
    if not 0 <= one <= zero:
        raise ValueError("emergency loss ordering failed")
    return zero, one


def lines(p, x):
    """Each row is an intercept and loss slope at a regular-outage vertex."""
    d = max(E["common_loss"])
    if not (0 <= p <= 1 and (p == 0 or p >= d) and max(PLAN7["primary_outage"]) <= d):
        raise ValueError("unsupported outage geometry")
    a, b = penalties(x)
    rows = []
    for r, c, loss in corners(p):
        if loss != d:
            continue
        z = (1-c)*p*r + c*min(p, r)
        single = p+r-2*z
        independent = fsum(w*x[k] for k, w in zip(MODES, station_mix(p, r, c, d, 2), strict=True))
        # Assign the dependent part to the most costly station states first.
        overlap = min(z, d)
        excess = a*(overlap-d*z) + b*(min(single, d-overlap)-d*single)
        rows.append(dict(primary=r, coupling=c, both=z, independent=independent,
                         loss=max(0., excess)))
    return rows


def tolerance(rows, target):
    if any(row["independent"] < target for row in rows):
        return None
    return min([1.] + [(r["independent"]-target)/r["loss"] for r in rows if r["loss"] > 0])


def worst(rows, dependence=0., blackout=0.):
    if not 0 <= dependence <= 1 or not 0 <= blackout <= 1 or dependence*blackout:
        raise ValueError("choose one stress within [0,1]")
    return (1-blackout)*min(row["independent"]-dependence*row["loss"] for row in rows)


def report(cells, p, plan):
    target = plan["target"]
    models = {field: lines(p, {m: cells[m][field] for m in MODES}) for field in FIELDS}

    def point(dependence=0., blackout=0.):
        scores = {k: worst(v, dependence, blackout) for k, v in models.items()}
        return dict(**scores, status=decision(scores["lower"], scores["upper"], target))

    baseline = point()
    cap = {k: tolerance(v, target) for k, v in models.items()}
    outage = {k: 1-target/baseline[k] if baseline[k] >= target else None for k in FIELDS}
    return dict(conditional=cells, baseline=baseline, vertices=models,
                dependence_limit=cap, blackout_limit=outage,
                dependence=[dict(weight=w, **point(dependence=w)) for w in plan["dependence_mix"]],
                blackout=[dict(probability=s, **point(blackout=s)) for s in plan["extra_blackout"]])
