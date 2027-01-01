"""Fixed two-reserve strategy conditional on no permanent workshop outage."""
from dataclasses import dataclass

import numpy as np

from ..adaptive import budget
from ..lineage import EXTRA, P3, inspect_builds
from ..phase8.emergency import MODES, provision
from ..phase11.mission import jobs
from ..phase11.workshops import Policy
from ..phase13.control import BUDGET, MULT, RESERVES, Controller


@dataclass(frozen=True)
class Arm:
    cost: int
    success: float
    late: float
    retain: float
    reserve_success: float
    reserve_late: float

    def policy(self):
        if type(self.cost) is not int or self.cost <= 0 or RESERVES*MULT*self.cost > BUDGET:
            raise ValueError("infeasible two-reserve order")
        if not (0 <= self.reserve_success <= 1 and 0 <= self.reserve_late <= 1):
            raise ValueError("invalid reserve probabilities")
        return Policy(1, success=self.success, late=self.late, retain=self.retain)


def startups(arm, uniforms):
    """Successful reserves start for G2 or, with an extra delay, G3."""
    success, delay = uniforms
    ok = success < arm.reserve_success
    late = ok & (delay < arm.reserve_late)
    return ok.sum(axis=1), late.sum(axis=1)


def commission(fleet, binary, g, live, lag, event, starts):
    fleet.step(binary, g, live, lag, event, {}, "both" if g == 0 else "eager")
    if g == 0:
        # Phase 13 paid and credited both. Replace only their availability.
        ok, late = starts
        fleet.active += ok-late-RESERVES
        fleet.pending += late


def path(binary, inputs, case, arm, events, starts):
    data, enabled, backup, handoff = inputs
    d, losses = budget(provision(2)[0], binary)
    n = len(handoff)
    fleet = Controller(arm.policy(), n, arm.cost, 0)
    live = np.ones((n, 1), bool)
    bad = np.zeros_like(live)
    lag = np.zeros(live.shape)
    unsafe = np.zeros(n, bool)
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
            commission(fleet, binary, g, live, lag, events[g], starts)
    spent = BUDGET-fleet.balance
    if np.any(fleet.spare) or np.any(spent != (fleet.paid+RESERVES*MULT)*arm.cost):
        raise RuntimeError("unfunded activation")
    return first, outcomes, spent


def evaluate(inputs, case, arm, events, uniforms):
    starts = startups(arm, uniforms)
    first, binary, b = path(True, inputs, case, arm, events, starts)
    other, three, t = path(False, inputs, case, arm, events, starts)
    if not np.array_equal(first, other):
        raise RuntimeError("inconsistent founder histories")
    choose = first.all(axis=1)
    return {m: np.where(choose, binary[m], three[m]) for m in MODES}, np.where(choose, b, t)
