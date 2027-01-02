"""Phase 4 return costs, downstream queues and an observable G1 decision."""
from dataclasses import dataclass, replace
import json
from math import exp, isfinite

import numpy as np

from .design import LIMIT_KG, LIMIT_KW, LIMIT_KWH, PLAN, ROOT, anchors
from .lineage import Hardware, P3, PHASE, Policy, inspect_builds
from .mission import thresholds
from .routing import OWNERS, SPARE

P4 = json.loads((ROOT / "phase4-plan.json").read_text())


@dataclass(frozen=True)
class Case:
    copy: float
    scale: float
    back: float
    service: float

    def __post_init__(self):
        if not (0 <= self.copy <= 1 and 0 <= self.back <= 1 and
                isfinite(self.scale) and self.scale >= 0 and 0 <= self.service <= 4):
            raise ValueError("invalid logistics inputs")

    @property
    def name(self):
        return f"copy{self.copy:g}_scale{self.scale:g}_return{self.back:g}_service{self.service:g}"

    @property
    def flight(self):
        return self.scale*PHASE["transfer_kwh"]/PHASE["transfer_kw"]

    @property
    def return_h(self):
        return self.back*self.flight

    def fits(self, d):
        energy = self.scale*PHASE["transfer_kwh"] + self.return_h*P4["return_kw"]
        return (d.mass+self.scale*PHASE["transfer_kg"] <= LIMIT_KG
                and d.energy+energy <= LIMIT_KWH)


@dataclass(frozen=True)
class Continuation(Hardware):
    """Binary continuation after prepaying for the three-child option."""
    @property
    def debit(self):
        return super().debit + P3["routing_effort"]

    def losses(self):
        # Binary normally debits 1/6 per slot. Shift 1/18 back into each
        # founder build and take 1/36 more from each of the four G2 slots.
        losses = list(super().losses())
        for i in range(6):
            losses[i] *= exp(anchors.BETA*self.debit*(-1/18 if i < 2 else 1/36))
        # Preserve bitwise equality of the first two thresholds.
        three = Hardware("three", 5, True, "none", P3["routing_effort"], self.third)
        losses[:2] = three.losses()[:2]
        return tuple(losses)


def couple(data, q, choice):
    """One draw per mission chooses A, B or an independent C for the whole path."""
    if not 0 <= q <= 1:
        raise ValueError("invalid copy probability")
    c = data.third_open.copy()
    for g, gen in enumerate(data.gens):
        c[:, g] = np.where(choice < q/2, gen.reference[:, 0],
                           np.where(choice < q, gen.reference[:, 1], c[:, g]))
    return replace(data, third_open=c)


def switch(d, case, first_two):
    """True selects binary. Only already released slots and known prices enter."""
    pressure = not case.fits(d) or 32*case.service > 2*(d.window-d.hours)
    return first_two.all(axis=1) & pressure


def transport(d, case, live, outage, handoff):
    owners = np.broadcast_to(OWNERS, (len(live), 8)).copy()
    active = live[:, OWNERS] & ~outage[:, None]
    lag = np.zeros(active.shape)
    spare = live & SPARE
    free = np.zeros(len(live))
    slack = d.window-d.hours
    orphan = ~active & (live.any(axis=1) & ~outage)[:, None]
    stats = {k: np.zeros(len(live), dtype=int) for k in
             ("moved", "no_spare", "resource_denied", "late_denied", "queued")}
    stats["requests"] = orphan.sum(axis=1)
    fits = case.fits(d)
    for r, j in zip(*np.nonzero(orphan)):
        if not spare[r].any():
            stats["no_spare"][r] += 1
            continue
        if not fits:
            stats["resource_denied"][r] += 1
            continue
        arrival = free[r] + case.flight + case.scale*handoff[r, j]
        stats["queued"][r] += int(free[r] > 0)
        if arrival > 7*slack:
            stats["late_denied"][r] += 1
            continue
        parent = spare[r].argmax()
        spare[r, parent] = False
        owners[r, j] = parent
        active[r, j] = True
        free[r] = arrival + case.return_h
        lag[r, j] = max(0., arrival-slack)
        stats["moved"][r] += 1
    stats["return_h"] = stats["moved"]*case.return_h
    stats["return_kwh"] = stats["return_h"]*P4["return_kw"]
    return owners, active, lag, stats


def clearance(live, lag, service):
    """FCFS finish times via the prefix maximum of arrival minus prior service."""
    if service == 0:
        return np.where(live, lag, 0.)
    order = np.argsort(np.where(live, lag, np.inf), axis=1, kind="stable")
    arrival = np.take_along_axis(lag, order, axis=1)
    prior = np.arange(lag.shape[1])*service
    finish = np.maximum.accumulate(arrival-prior, axis=1)+prior+service
    result = np.zeros_like(finish)
    np.put_along_axis(result, order, finish, axis=1)
    return np.where(live, result, 0.)


def downstream(d, g, parents, ready, lag, service):
    start = clearance(ready, lag, service)
    first = start + d.hours
    second = np.maximum(first, d.window) + d.hours
    siblings = np.diff(parents, prepend=-1) == 0
    finish = np.where(siblings, second[:, parents], first[:, parents])
    planned = ready[:, parents]
    active = planned & (finish <= (6-g)*2*d.window + 1e-9)
    delay = np.maximum(0., finish-2*d.window)
    missed = (planned & ~active).sum(axis=1)
    waited = ((start > lag+service+1e-9) & ready).sum(axis=1)
    return active, delay, missed, waited


def simulate(d, data, case):
    d.validate()
    if (d.energy+case.service*P4["service_kw"] > LIMIT_KWH or
            not all(0 < k <= LIMIT_KW for k in
                    (P4["service_kw"], P4["return_kw"], PHASE["transfer_kw"]))):
        raise ValueError("service exceeds resource limit")
    n = len(data.handoff)
    live = np.ones((n, 1), dtype=bool)
    bad = np.zeros_like(live)
    lag = np.zeros(live.shape)
    bad_gens = np.zeros(n, dtype=int)
    stats = {k: np.zeros(n, dtype=int) for k in ("missed", "waited", "clearances")}
    for g, (gen, loss) in enumerate(zip(data.gens, thresholds(d), strict=True)):
        ready = live & ~gen.power[:, None]
        if g == 2 and d.topology == "three":
            owners, active, lag, moves = transport(d, case, live, gen.power, data.handoff)
            stats.update(moves)
            source = np.take_along_axis(bad, owners, axis=1)
        else:
            parents = np.arange(len(loss))//(len(loss) if g == 0 else 2)
            if g == 5 and d.topology == "three":
                parents = np.delete(np.arange(64)//2, [15, 31, 47])
            source = bad[:, parents]
            if g < 3:
                active = ready[:, parents]
                lag = np.zeros(active.shape)
            else:
                active, lag, missed, waited = downstream(d, g, parents, ready, lag, case.service)
                stats["missed"] += missed
                stats["waited"] += waited
                stats["clearances"] += ready.sum(axis=1)
        live, bad, _, _ = inspect_builds(d, data, g, loss, active, source, P3["inheritance"])
        if g == 0:
            first_two = live[:, :2].copy()
        bad_gens += bad.any(axis=1)
    stats["joint"] = (bad_gens == 0) & ((live & ~bad).sum(axis=1) >= 50)
    stats["repeated"] = bad_gens >= 2
    stats["any_bad"] = bad_gens > 0
    stats["binary"] = np.full(n, d.topology == "binary")
    return first_two, stats


def compare_schedules(data, case, banks):
    d = Policy("carry", banks).hardware
    first, three = simulate(d, data, case)
    use_binary = switch(d, case, first)
    if not use_binary.any():
        return three, three
    other, binary = simulate(Continuation("binary", 5, True, "none", 0, d.third), data, case)
    if not np.array_equal(first, other):
        raise RuntimeError("first two decisions differ before switching")
    adaptive = {k: np.where(use_binary, binary.get(k, 0), v) for k, v in three.items()}
    return three, adaptive
