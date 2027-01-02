"""Spend one terminal slot on the first eligible G2 or G3 release gap."""
from dataclasses import replace
from functools import lru_cache
from math import isclose

import numpy as np

from ..design import EFFORT, LIMIT_H, LIMIT_KG, LIMIT_KWH
from ..phase19.engine import (ARM, BUDGET, Controller, E, EXTRA, MODES, MULT, P3, RESERVES,
                              allocation, anchors, commission, inspect_builds, jobs, provision,
                              startups, subset)
from ..phase21.response import POLICY, losses, thresholds


@lru_cache(None)
def ledger(penalty):
    """Pay even when a replacement fails. Keep all pre-G6 allocations intact."""
    d, paid, _ = allocation(True, *POLICY)
    original = allocation(True, 0, False)[1][-1][0]
    cap = 1-anchors.PROTECTED_YIELD
    debit = np.log(paid[-1][-1]/cap)/anchors.BETA
    last = paid[-1][:-1]*np.exp(anchors.BETA*debit/63)
    actual = last*(last/original)**(penalty-1)
    planned = np.concatenate([*paid[:-1], [cap], last])
    policy, resources = provision(2)
    effort = np.log((1-anchors.BASELINE_YIELD)/planned).sum()/anchors.BETA+d.debit+policy.charge
    # Two founder shifts stay compatible with the optional third child.
    # In binary, serialize all clearance work before each pair of builds.
    deadline = 2*LIMIT_H/13+11*d.hours+20+(8+16+32)*2.5+E["startup_hours"]
    if (len(planned) != 126 or len(last) != 63 or not isclose(effort, EFFORT, rel_tol=0, abs_tol=1e-10)
            or not 1 <= penalty <= 1.15 or np.any(actual > 1-anchors.BASELINE_YIELD)
            or deadline > LIMIT_H or resources["kg"]+.05 > LIMIT_KG
            or resources["kwh"]+BUDGET/1000 > LIMIT_KWH):
        raise ValueError("replacement outside envelope")
    actual.setflags(write=False)
    return actual, float(debit), float(effort), deadline


def candidates(inputs):
    """Conservative replay filter, never used by the controller."""
    data, enabled, _, handoff = inputs
    d = allocation(True, *POLICY)[0]
    mask = np.zeros(len(handoff), bool)
    for g, loss in enumerate(losses(True, 0)[:3]):
        active = np.ones((len(mask), len(loss)), bool)
        live, bad, _, _ = inspect_builds(d, data, g, loss, active, ~active, P3["inheritance"],
                                          enabled=enabled[:, g])
        # No possible first rejection or inherited defect outside this set.
        mask |= (~live | bad).any(axis=1)
    return mask


def request(active, released, used):
    """Decisions use only executed slots, observed releases and prior spending."""
    missing = active & ~released
    return active.all(axis=1) & (missing.sum(axis=1) == 1) & ~used, missing.argmax(axis=1)


def replacement(data, g):
    """Move only private slot draws. Keep the current shared environment."""
    gens = list(data.gens)
    retired = gens[5]
    gens[g] = replace(gens[g], build=retired.build[:, -1:], defect=retired.defect[:, -1:],
                      votes=retired.votes[:, :, -1:])
    inherit, errors = list(data.inherit), list(data.third_error)
    inherit[g] = inherit[5][:, -1:]
    errors[g] = errors[5][:, -1:]
    return replace(data, gens=gens, inherit=inherit, third_error=errors)


def binary(inputs, case, events, uniforms, response, penalties):
    """The targeted and adaptive rules coincide where the G2 reserve is spent."""
    data, enabled, backup, handoff = inputs
    n = len(handoff)
    d = allocation(True, *POLICY)[0]
    early = thresholds(True, response, 1.)
    fleet = Controller(ARM.policy(), n, ARM.cost, 0)
    starts = startups(ARM, uniforms)
    live = np.ones((n, 1), bool)
    bad = np.zeros_like(live)
    lag = np.zeros(live.shape)
    unsafe = np.zeros(n, bool)
    used = np.zeros(n, np.uint8)
    accepted = np.zeros(n, bool)
    for g, loss in enumerate(early[:5]):
        ready = fleet.allocate(live & ~data.gens[g].power[:, None], lag)
        use = enabled[:, g]
        build = (d.hours-(~use)*EXTRA["hours"])[:, None]
        active, source, lag = jobs(d, g, len(loss), ready, bad, lag, case, build, data, backup, handoff)
        live, bad, _, _ = inspect_builds(d, data, g, loss, active, source, P3["inheritance"], enabled=use)
        if g == 0:
            regular = live.all(axis=1)
        if g in (1, 2):
            fire, col = request(active, live, used != 0)
            fire &= regular
            rows = np.flatnonzero(fire)
            if len(rows):
                # Same parent, same inspection conditions and same response
                # fraction as the failed slot. Never repeat an accepted release.
                slot = col[rows]
                retry, defective, _, _ = inspect_builds(
                    d, replacement(data, g), g, loss[col, None], fire[:, None],
                    np.take_along_axis(source, col[:, None], axis=1), P3["inheritance"], enabled=use)
                live[rows, slot] = retry[rows, 0]
                bad[rows, slot] = defective[rows, 0]
                accepted[rows] = retry[rows, 0]
                used[rows] = g+1
        unsafe |= bad.any(axis=1)
        commission(fleet, True, g, live, lag, events[g], starts)

    spent = BUDGET-fleet.balance
    if (fleet.spare.any() or np.any(spent != (fleet.paid+RESERVES*MULT)*ARM.cost)
            or spent.max()+500 > BUDGET):
        raise RuntimeError("activation ledger")
    out = {price: np.zeros((n, len(MODES)), bool) for price in penalties}
    # Only the paid rows are consumed. Other rows retain the full Phase 21 path.
    if used.any():
        ready = fleet.allocate(live & ~data.gens[5].power[:, None], lag)
        use = enabled[:, 5]
        build = (d.hours-(~use)*EXTRA["hours"])[:, None]
        for j, mode in enumerate(MODES):
            active, source, finish = jobs(d, 5, 63, ready, bad, lag, case, build,
                                          data, backup, handoff, mode)
            if finish.any() or np.any(active.sum(axis=1) > 63):
                raise RuntimeError("binary service envelope")
            for price, penalty in penalties.items():
                loss = ledger(penalty)[0]
                children, defects, _, _ = inspect_builds(
                    d, data, 5, loss, active, source, P3["inheritance"], enabled=use)
                out[price][:, j] = (used > 0) & ~unsafe & ~defects.any(axis=1) & (
                    (children & ~defects).sum(axis=1) >= 50)
    return used, accepted, out


def interventions(inputs, case, events, uniforms, profiles, penalties, *, filter_rows=True):
    mask = candidates(inputs) if filter_rows else np.ones(len(inputs[-1]), bool)
    rows = np.flatnonzero(mask)
    if rows.size:
        sub, draws = subset(inputs, events, mask)
    for name, profile in profiles.items():
        used = np.zeros(len(mask), np.uint8)
        accepted = np.zeros(len(mask), bool)
        out = {p: np.zeros((len(mask), len(MODES)), bool) for p in penalties}
        if rows.size:
            used[rows], accepted[rows], values = binary(
                sub, case, draws, uniforms[:, mask], tuple(profile), penalties)
            for price in penalties:
                out[price][rows] = values[price]
        yield name, used, accepted, out
