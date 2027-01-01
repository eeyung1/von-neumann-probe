"""Observe the current workshop state before deciding whether to bank pairs."""
import numpy as np

from ..adaptive import budget
from ..lineage import EXTRA, P3, inspect_builds
from ..phase8.emergency import MODES, provision
from ..phase11.mission import jobs
from .control import BUDGET, RESERVES, Controller


def path(binary, inputs, case, policy, events, cost, prepaid, tables, probe):
    """Replay the Phase 11 parent schedule with a priced boundary decision."""
    data, enabled, backup, handoff = inputs
    d, losses = budget(provision(2)[0], binary)
    n = len(handoff)
    fleet = Controller(policy, n, cost, prepaid)
    live = np.ones((n, 1), bool)
    bad = np.zeros_like(live)
    lag = np.zeros(live.shape)
    unsafe = np.zeros(n, bool)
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
                outcomes[mode] = (count >= 50) & ~unsafe & ~defects.any(axis=1)
                continue
            live, bad, lag = children, defects, finish
            if g == 0:
                first = live[:, :2].copy()
            unsafe |= defects.any(axis=1)
            action = probe[1] if probe and probe[0] == g else None
            keys.append(fleet.step(binary, g, live, lag, events[g], tables.get(g, {}), action))
    spent = BUDGET-fleet.balance
    metrics = dict(spent_wh=spent, reserves=RESERVES-fleet.spare,
                   attempts=fleet.paid, interrupted=fleet.paid-fleet.attempts,
                   changed=fleet.changed > 0)
    return first, outcomes, np.stack(keys), metrics


def evaluate(inputs, case, policy, events, cost, prepaid=0, tables=None, probe=None):
    args = (inputs, case, policy, events, cost, prepaid, tables or {}, probe)
    a, b, keys, metrics = path(True, *args)
    a2, t, keys2, metrics2 = path(False, *args)
    if not np.array_equal(a, a2):
        raise RuntimeError("founder histories disagree")
    use = a.all(axis=1)
    outcomes = {m: np.where(use, b[m], t[m]) for m in MODES}
    stats = {k: np.where(use, metrics[k], metrics2[k]) for k in metrics}
    return outcomes, np.where(use, keys, keys2), stats
