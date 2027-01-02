"""Capacity-constrained continuation of the frozen adaptive mission algorithm."""
import numpy as np

from ..adaptive import P5, TERMINAL, budget, reassign, stations
from ..design import LIMIT_KWH
from ..lineage import EXTRA, P3, inspect_builds
from ..logistics import P4, transport
from ..phase8.emergency import MODES, Router, provision
from .workshops import Fleet

SERVICES = dict(zip(MODES, ((2, 0), (1, 0), (1, 1), (0, 2)), strict=True))


def jobs(d, g, width, ready, bad, lag, case, hours, data, backup, handoff, mode=None):
    """Reuse Phase 8 transfer, queue and reassignment rules after line allocation."""
    gen = data.gens[g]
    flexible = d.topology == "three"
    if g == 2 and flexible:
        owners, active, lag, _ = transport(d, case, ready, gen.power, data.handoff)
        return active, np.take_along_axis(bad, owners, axis=1), lag
    parents = np.arange(width)//(width if g == 0 else 2)
    if g < 3:
        active = ready[:, parents]
        return active, bad[:, parents], np.zeros(active.shape)
    if g == 5:
        normal, emergency = SERVICES[mode]
        router = Router(backup, np.full(len(ready), normal), np.full(len(ready), emergency))
        start = router(ready, lag, case.service, 2, {})
        if flexible:
            parents = TERMINAL
    else:
        start = stations(ready, lag, case.service, backup[:, g-3])
    first = start+hours
    second = np.maximum(first, d.window)+hours
    if g == 5 and flexible:
        if np.any(lag[ready] > P5["decision_hour"]):
            raise RuntimeError("parent state unavailable at reassignment")
        owners, _ = reassign(d, case, ready, second, handoff)
    else:
        owners = np.broadcast_to(parents, (len(ready), len(parents)))
    sibling = np.diff(parents, prepend=-1) == 0
    end = np.where(sibling, np.take_along_axis(second, owners, axis=1),
                   np.take_along_axis(first, owners, axis=1))
    planned = np.take_along_axis(ready, owners, axis=1)
    active = planned & (end <= (6-g)*2*d.window+1e-9)
    return active, np.take_along_axis(bad, owners, axis=1), np.maximum(0., end-2*d.window)


def continuation(binary, inputs, case, policy, events):
    data, enabled, backup, handoff = inputs
    strategy, _ = provision(2)
    d, losses = budget(strategy, binary)
    if d.energy+case.service*P4["service_kw"] > LIMIT_KWH:
        raise ValueError("unfunded clearance")
    n = len(handoff)
    fleet = Fleet(policy, n)
    live = np.ones((n, 1), bool)
    bad = np.zeros_like(live)
    lag = np.zeros(live.shape)
    released_bad = np.zeros(n, bool)
    outcomes = {}
    for g, (gen, loss) in enumerate(zip(data.gens, losses, strict=True)):
        ready = fleet.allocate(live & ~gen.power[:, None], lag)
        use = enabled[:, g]
        hours = (d.hours-(~use)*EXTRA["hours"])[:, None]
        # G1-G5 are common to all conditional G6 service outcomes.
        for mode in MODES if g == 5 else (None,):
            active, source, finish = jobs(d, g, len(loss), ready, bad, lag, case, hours,
                                          data, backup, handoff, mode)
            children, defects, _, _ = inspect_builds(d, data, g, loss, active, source,
                                                      P3["inheritance"], enabled=use)
            if g == 5:
                count = (children & ~defects).sum(axis=1)
                unsafe = released_bad | defects.any(axis=1)
                outcomes[mode] = dict(joint=(count >= 50) & ~unsafe,
                                      short=count < 50, bad=unsafe, conforming=count)
                continue
            live, bad, lag = children, defects, finish
            if g == 0:
                first = live[:, :2].copy()
            if np.any(lag[live] >= 2*d.window):
                raise RuntimeError("release crosses more than one boundary")
            released_bad |= bad.any(axis=1)
            fleet.advance(live, lag, events[g])
    metrics = dict(blocked=fleet.blocked > 0, blocked_parents=fleet.blocked,
                   attempts=fleet.attempts, commissioned=fleet.added, active_g6=fleet.active,
                   fatal=fleet.destroyed)
    return first, outcomes, metrics


def simulate(inputs, case, policy, events):
    """Frozen cutoff zero selects binary exactly when the first two releases pass."""
    first, binary, b = continuation(True, inputs, case, policy, events)
    other, three, t = continuation(False, inputs, case, policy, events)
    if not np.array_equal(first, other):
        raise RuntimeError("founder history mismatch")
    choose = first.all(axis=1)

    def select(x, y):
        return {key: np.where(choose, x[key], y[key]) for key in x}

    return ({m: select(binary[m], three[m]) for m in MODES},
            dict(binary=choose, **select(b, t)))
