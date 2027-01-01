"""Matched paths with at most one paid restart and complete carrier returns."""
from dataclasses import dataclass, replace
import json
from math import isfinite

import numpy as np

from ..adaptive import P5, TERMINAL, budget, reassign, stations
from ..design import LIMIT_KG, LIMIT_KW, LIMIT_KWH, ROOT
from ..lineage import EXTRA, P3, PHASE, inspect_builds
from ..logistics import Case, P4
from ..routing import OWNERS, SPARE
from ..phase8.emergency import MODES, Router, provision
from ..phase11.mission import SERVICES
from ..phase11.workshops import Events
from ..phase13.control import BUDGET, MULT, RESERVES, Controller
from ..phase14.engine import commission, path, startups
from ..phase14.study import ARMS

DIR = ROOT/"phase15"
PLAN = json.loads((DIR/"plan.json").read_text())
ARM = ARMS["both_instant"]


@dataclass(frozen=True)
class Route(Case):
    return_kw: float
    duration: float

    @property
    def return_h(self):
        return self.duration*self.flight

    def ledger(self, d):
        return dict(kg=d.mass+self.scale*PHASE["transfer_kg"],
                    kwh=d.energy+self.scale*PHASE["transfer_kwh"]+
                    self.return_kw*self.return_h+self.service*P4["service_kw"])

    def fits(self, d):
        row = self.ledger(d)
        return (row["kg"] <= LIMIT_KG and row["kwh"] <= LIMIT_KWH
                and self.duration >= 1 and isfinite(self.duration)
                and 0 < self.return_kw <= LIMIT_KW and PHASE["transfer_kw"] <= LIMIT_KW)


def route(case, name, generation):
    kw, duration, stages = PLAN["routes"][name]
    if generation not in stages:
        kw, duration = P4["return_kw"], 1.
    return Route(case.copy, case.scale, 1., case.service, kw, duration)


def check_budget(hours):
    # Reserve once before any decision. The integer purchase count is unchanged.
    wh = PLAN["restart_wh"]
    if not (0 < hours <= 20 and 0 < wh/1000/hours <= LIMIT_KW
            and (BUDGET-wh)//ARM.cost == BUDGET//ARM.cost):
        raise ValueError("restart changes purchasing power or exceeds timing or power")
    for binary in (False, True):
        d, _ = budget(provision(2)[0], binary)
        if d.hours+hours > d.window:
            raise ValueError("restart does not fit early shift")
        if binary and d.hours+hours+32*2.5 > d.window:
            raise ValueError("binary clearance cannot absorb delay")


def dispatch(d, carrier, ready, handoff, downtime):
    """G3 serial carrier. Travel starts only after the workshop restarts."""
    owners = np.broadcast_to(OWNERS, (len(ready), 8)).copy()
    active = ready[:, OWNERS]
    lag = np.zeros(active.shape)
    spare = ready & SPARE
    free = downtime.astype(float)
    moved = np.zeros(len(ready), int)
    if carrier.fits(d):
        for r, j in zip(*np.nonzero(~active & spare.any(axis=1)[:, None])):
            if not spare[r].any():
                continue
            arrival = free[r]+carrier.flight+carrier.scale*handoff[r, j]
            if arrival > 7*(d.window-d.hours) or arrival+carrier.return_h > 2*d.window:
                continue
            parent = spare[r].argmax()
            owners[r, j] = parent
            spare[r, parent] = False
            active[r, j] = True
            free[r] = arrival+carrier.return_h
            lag[r, j] = max(0., arrival+d.hours-d.window)
            moved[r] += 1
    return owners, active, lag, moved


def downstream(d, g, ready, lag, hours, backup, handoff, carrier, downtime, mode):
    # Delay station startup too. Arrival times already include prior carryover.
    offset = downtime[:, None]
    arrival = np.maximum(0., lag-offset)
    if g == 5:
        normal, emergency = SERVICES[mode]
        router = Router(backup, np.full(len(ready), normal), np.full(len(ready), emergency))
        start = offset+router(ready, arrival, carrier.service, 2, {})
        parents = TERMINAL
    else:
        start = offset+stations(ready, arrival, carrier.service, backup[:, g-3])
        parents = np.arange(2*ready.shape[1])//2
    first = start+hours
    second = np.maximum(first, d.window)+hours
    owners = np.broadcast_to(parents, (len(ready), len(parents)))
    moved = np.zeros(len(ready), int)
    if g == 5:
        if np.any(lag[ready] > P5["decision_hour"]) or np.any(downtime > P5["decision_hour"]):
            raise RuntimeError("late decision state")
        owners, moved = reassign(d, carrier, ready, second, handoff)
    sibling = np.diff(parents, prepend=-1) == 0
    end = np.where(sibling, np.take_along_axis(second, owners, axis=1),
                   np.take_along_axis(first, owners, axis=1))
    active = np.take_along_axis(ready, owners, axis=1) & (end <= (6-g)*2*d.window+1e-9)
    return owners, active, np.maximum(0., end-2*d.window), moved


def flexible(inputs, case, events, starts, route_name, boundary, hours):
    data, enabled, backup, handoff = inputs
    d, losses = budget(provision(2)[0], False)
    n = len(handoff)
    fleet = Controller(ARM.policy(), n, ARM.cost, 0)
    live = np.ones((n, 1), bool)
    bad = np.zeros_like(live)
    lag = np.zeros(live.shape)
    unsafe = np.zeros(n, bool)
    outcomes, moves = {}, {}
    for g, (gen, loss) in enumerate(zip(data.gens, losses, strict=True)):
        ready = fleet.allocate(live & ~gen.power[:, None], lag)
        use = enabled[:, g]
        build = (d.hours-(~use)*EXTRA["hours"])[:, None]
        down = (boundary == g)*hours
        for mode in MODES if g == 5 else (None,):
            if g < 2:
                owners = np.arange(len(loss))//(2 if g else len(loss))
                active, source = ready[:, owners], bad[:, owners]
                finish = np.zeros(active.shape)
            else:
                if g == 2:
                    owners, active, finish, moves["g3"] = dispatch(
                        d, route(case, route_name, 3), ready, data.handoff, down)
                else:
                    owners, active, finish, moved = downstream(
                        d, g, ready, lag, build, backup, handoff, route(case, route_name, 6), down, mode)
                    if g == 5:
                        moves[mode] = moved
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
            commission(fleet, False, g, live, lag, events[g], starts)
    spent = BUDGET-fleet.balance
    if np.any(fleet.spare) or np.any(spent != (fleet.paid+RESERVES*MULT)*ARM.cost):
        raise RuntimeError("activation ledger mismatch")
    return first, outcomes, spent, moves


def subset(inputs, events, mask):
    """Retain the original potential draws for the three-child continuation."""
    data, enabled, backup, handoff = inputs
    gens = [replace(g, power=g.power[mask], depot=g.depot[mask], multiplier=g.multiplier[mask],
                    reference=g.reference[mask], build=g.build[mask], defect=g.defect[mask],
                    votes=g.votes[:, mask], repair=tuple(x[mask] for x in g.repair))
            for g in data.gens]
    sample = replace(data, gens=gens, inherit=[x[mask] for x in data.inherit],
                     third_error=[x[mask] for x in data.third_error], third_open=data.third_open[mask],
                     handoff=data.handoff[mask])
    draws = [Events(e.retention[mask], e.commissioning[mask], e.delay[mask], e.blackout[mask])
             for e in events]
    return (sample, enabled[mask], backup[mask], handoff[mask]), draws


def matched(inputs, case, events, uniforms, boundary, routes):
    # Binary has no transfers. Even 32 serial clearances plus downtime fit
    # before the second shift, so its outcomes are identical across arms.
    starts = startups(ARM, uniforms)
    first, binary, spent = path(True, inputs, case, ARM, events, starts)
    mask = ~first.all(axis=1)
    sub, draws = subset(inputs, events, mask)
    short = tuple(x[mask] for x in starts)
    for name in routes:
        for hours in (0, *PLAN["restart_hours"]):
            joint = {m: v.copy() for m, v in binary.items()}
            costs = spent.copy()
            moves = {k: 0 for k in ("g3", *MODES)}
            if mask.any():
                other, out, costs[mask], moved = flexible(sub, case, draws, short, name,
                                                         boundary[mask], hours)
                if not np.array_equal(first[mask], other):
                    raise RuntimeError("founder histories disagree")
                for m in MODES:
                    joint[m][mask] = out[m]
                moves = {k: int(v.sum()) for k, v in moved.items()}
            if hours:
                costs += PLAN["restart_wh"]
            if np.any(costs > BUDGET):
                raise RuntimeError("restart budget exceeded")
            yield name, hours, joint, moves, int(costs.max())
