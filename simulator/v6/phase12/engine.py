"""Observe the current workshop state before deciding whether to bank pairs."""
import numpy as np

from ..adaptive import budget
from ..lineage import EXTRA, P3, inspect_builds
from ..phase8.emergency import MODES, provision
from ..phase11.mission import jobs
from ..phase11.workshops import Fleet


def observe(fleet, binary, g, live, lag):
    # Exclude later completions, latent quality, future queues and current draws.
    ready = (live & (lag <= 0)).sum(axis=1)
    available = ready+fleet.credit+fleet.deferred
    # Mixed radix encoding. At most 65 children through G5 and 35 active lines.
    key = np.full(len(live), 2*g+int(binary))
    for value in (ready, available, fleet.active, fleet.pending):
        key = key*66+value
    return key, available


def advance(fleet, live, lag, event, hold):
    """A deferred proposal retains its contributions, but loses this time step."""
    if not hold.any():
        fleet.advance(live, lag, event)
        return
    bank = fleet.credit+fleet.deferred+(live & (lag <= 0)).sum(axis=1)
    fleet.credit[hold] = 0
    fleet.deferred[hold] = 0
    # Still register late releases for next time and mature prior pending lines.
    fleet.advance(live & (~hold[:, None] | (lag > 0)), lag, event)
    keep = hold & ~fleet.destroyed
    fleet.credit[keep] = bank[keep]


def path(binary, inputs, case, policy, events, veto):
    """Instrument the Phase 11 build loop without changing its frozen files."""
    data, enabled, backup, handoff = inputs
    d, losses = budget(provision(2)[0], binary)
    n = len(handoff)
    fleet = Fleet(policy, n)
    live = np.ones((n, 1), bool)
    bad = np.zeros_like(live)
    lag = np.zeros(live.shape)
    unsafe = np.zeros(n, bool)
    held = np.zeros(n, int)
    keys = []
    outcomes = {}
    for g, (gen, loss) in enumerate(zip(data.gens, losses, strict=True)):
        ready = fleet.allocate(live & ~gen.power[:, None], lag)
        use = enabled[:, g]
        hours = (d.hours-(~use)*EXTRA["hours"])[:, None]
        for mode in MODES if g == 5 else (None,):
            active, source, finish = jobs(d, g, len(loss), ready, bad, lag, case, hours,
                                          data, backup, handoff, mode)
            children, defects, _, _ = inspect_builds(d, data, g, loss, active, source,
                                                      P3["inheritance"], enabled=use)
            if g == 5:
                count = (children & ~defects).sum(axis=1)
                outcomes[mode] = (count, (count >= 50) & ~unsafe & ~defects.any(axis=1))
                continue
            live, bad, lag = children, defects, finish
            if g == 0:
                first = live[:, :2].copy()
            unsafe |= defects.any(axis=1)
            state, credits = observe(fleet, binary, g, live, lag)
            eligible = (credits >= 2) & ~fleet.destroyed
            keys.append(np.where(eligible, state, -1))
            hold = eligible & np.isin(state, veto, kind="sort")
            held += hold
            advance(fleet, live, lag, events[g], hold)
    return first, outcomes, np.stack(keys), held, fleet.attempts


def evaluate(inputs, case, policy, events, veto=()):
    a, b, keys, held, spent = path(True, inputs, case, policy, events, veto)
    a2, t, keys2, held2, spent2 = path(False, inputs, case, policy, events, veto)
    if not np.array_equal(a, a2):
        raise RuntimeError("founder histories disagree")
    use = a.all(axis=1)
    outcomes = {m: tuple(np.where(use, x, y) for x, y in zip(b[m], t[m], strict=True))
                for m in MODES}
    return (outcomes, np.where(use, keys, keys2), np.where(use, held, held2),
            np.where(use, spent, spent2), b)
