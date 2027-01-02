"""Keep Phase 15 schedules and slot identities, change only planned protection."""
from functools import lru_cache
from math import isclose
import numpy as np

from ..adaptive import budget, P5
from ..design import EFFORT, anchors, LIMIT_KG, LIMIT_KWH, LIMIT_KW
from ..lineage import EXTRA, P3, inspect_builds
from ..phase8.emergency import E, MODES, provision
from ..phase11.mission import jobs
from ..phase13.control import BUDGET, MULT, RESERVES, Controller
from ..phase14.engine import commission, startups
from ..phase15.engine import ARM, check_budget, dispatch, downstream, route, subset

ARM_HOURS = 1.
ARM_KW = .5


@lru_cache(None)
def allocation(binary, through, local):
    """Fund monitoring and early protection by uniformly debiting G6."""
    if through not in (0, 2, 3, 4):
        raise ValueError("unknown protection prefix")
    policy, resources = provision(2)
    d, old = budget(policy, binary)
    effort = 2*P5["monitor_effort"] if local else 0.
    losses = [a.copy() for a in old]
    cap = 1-anchors.PROTECTED_YIELD
    for a in losses[:through]:
        effort += float(np.log(a/cap).sum())/anchors.BETA
        a.fill(cap)
    losses[-1] *= np.exp(anchors.BETA*effort/len(losses[-1]))
    remaining = np.log((1-anchors.BASELINE_YIELD)/np.concatenate(losses))/anchors.BETA
    total = remaining.sum()+d.debit+policy.charge+(2*P5["monitor_effort"] if local else 0.)
    if min(remaining) < 0 or not isclose(total, EFFORT, abs_tol=1e-10, rel_tol=0):
        raise ValueError("invalid prevention ledger")
    module_kwh = resources["max_draw_per_module_kwh"]+local*ARM_HOURS*ARM_KW
    if (module_kwh > E["energy_kwh"] or resources["kg"]+.05 > LIMIT_KG
            or resources["kwh"]+BUDGET/1000 > LIMIT_KWH or 2*ARM_KW > LIMIT_KW):
        raise ValueError("invalid control ledger")
    for h in (1, 20):
        check_budget(h)
    for a in losses:
        a.setflags(write=False)
    return d, losses, dict(total=float(total), from_g6=effort, module_kwh=module_kwh,
                           terminal_yield=float(1-losses[-1][0]))


def path(binary, inputs, case, events, starts, carrier, boundary, hours, policy):
    data, enabled, backup, handoff = inputs
    d, losses, _ = allocation(binary, *policy)
    n = len(handoff)
    fleet = Controller(ARM.policy(), n, ARM.cost, 0)
    live = np.ones((n, 1), bool)
    bad = np.zeros_like(live)
    lag = np.zeros(live.shape)
    unsafe = np.zeros(n, bool)
    outcomes = {}
    for g, (gen, loss) in enumerate(zip(data.gens, losses, strict=True)):
        ready = fleet.allocate(live & ~gen.power[:, None], lag)
        use = enabled[:, g]
        build = (d.hours-(~use)*EXTRA["hours"])[:, None]
        down = (boundary == g)*hours
        for mode in MODES if g == 5 else (None,):
            if binary or g < 2:
                active, source, finish = jobs(d, g, len(loss), ready, bad, lag, case, build,
                                              data, backup, handoff, mode)
            else:
                if g == 2:
                    owners, active, finish, _ = dispatch(
                        d, route(case, carrier, 3), ready, data.handoff, down)
                else:
                    owners, active, finish, _ = downstream(
                        d, g, ready, lag, build, backup, handoff, route(case, carrier, 6), down, mode)
                source = np.take_along_axis(bad, owners, axis=1)
            children, defects, _, _ = inspect_builds(d, data, g, loss, active, source,
                                                      P3["inheritance"], enabled=use)
            if g == 5:
                outcomes[mode] = ((children & ~defects).sum(axis=1) >= 50) & ~unsafe & ~defects.any(axis=1)
                continue
            live, bad, lag = children, defects, finish
            if g == 0:
                first = live[:, :2].copy()
            unsafe |= defects.any(axis=1)
            commission(fleet, binary, g, live, lag, events[g], starts)
    spent = BUDGET-fleet.balance
    if np.any(fleet.spare) or np.any(spent != (fleet.paid+RESERVES*MULT)*ARM.cost):
        raise RuntimeError("activation ledger mismatch")
    return first, outcomes, spent


def evaluate(inputs, case, events, uniforms, boundary, carrier, policy, times=(0, 1, 20)):
    # As in Phase 15, binary slack absorbs both modeled restart durations.
    starts = startups(ARM, uniforms)
    first, binary, spent = path(True, inputs, case, events, starts, carrier, boundary, 0, policy)
    mask = ~first.all(axis=1)
    sub, draws = subset(inputs, events, mask)
    for hours in times:
        if hours not in (0, 1, 20):
            raise ValueError("unverified downtime")
        out = {m: x.copy() for m, x in binary.items()}
        cost = spent.copy()
        if mask.any():
            other, flex, usage = path(False, sub, case, draws, tuple(x[mask] for x in starts),
                                      carrier, boundary[mask], hours, policy)
            if not np.array_equal(first[mask], other):
                raise RuntimeError("founder mismatch")
            cost[mask] = usage
            for m in MODES:
                out[m][mask] = flex[m]
        peak = int(cost.max())+(500 if hours else 0)
        if peak > BUDGET:
            raise RuntimeError("activation budget exceeded")
        yield hours, out, peak
