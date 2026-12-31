"""Phase 5 controllers, shared clearance queues and terminal reassignment."""
from dataclasses import dataclass
from functools import cache
import json
from math import log

import numpy as np

from .design import LIMIT_KWH, ROOT, anchors
from .lineage import EXTRA, P3, PHASE, Policy, inspect_builds
from .logistics import P4, Continuation, clearance, couple, transport
from .mission import thresholds

P5 = json.loads((ROOT / "phase5-plan.json").read_text())
TERMINAL = np.delete(np.arange(64)//2, [15, 31, 47])
SPARES = (7, 15, 23)


@dataclass(frozen=True)
class Strategy:
    name: str
    banks: str = "ABC"
    stations: int = 2
    switch: bool = True
    late: bool = False

    @property
    def charge(self):
        return ((self.stations-1)*P5["backup_effort"]
                + (self.banks == "dynamic")*P5["monitor_effort"]
                + self.late*P5["reroute_effort"])


STRATEGIES = (
    Strategy("fixed_one", stations=1, switch=False),
    Strategy("fixed_two", switch=False),
    Strategy("phase4", stations=1),
    Strategy("two_AB", "AB"),
    Strategy("two_ABC"),
    Strategy("dynamic", "dynamic"),
    Strategy("target", "dynamic", late=True),
)


@cache
def budget(strategy, binary):
    third = strategy.banks != "AB"
    d = (Continuation("binary", 5, True, "none", 0, third) if binary
         else Policy("carry", "ABC" if third else "AB").hardware)
    d.validate()
    losses = [a.copy() for a in thresholds(d)]
    # Spending is committed before observing G1, even on a binary continuation.
    left = 9
    for a in losses:
        k = min(len(a), left)
        a[:k] *= np.exp(anchors.BETA*strategy.charge/9)
        left -= k
    if np.concatenate(losses).max() > 1-anchors.BASELINE_YIELD:
        raise ValueError("unfunded policy")
    return d, losses


def decisions(signals):
    """Only diagnostic observations up to the current generation may be used."""
    def logit(p):
        return log(p/(1-p))
    evidence = np.cumsum(np.where(signals, 1, -1), axis=1)
    odds = logit(P5["independence_prior"]) + evidence*logit(P5["assumed_signal"])
    return odds >= logit(P5["enable_threshold"])


def observations(data, seed, block, case, regime):
    n = len(data.handoff)
    u = np.random.default_rng([seed, block, 3]).random(n)
    rng = np.random.default_rng([seed, block, 4])
    correct = rng.random((n, 6)) < regime["signal"]
    signals = correct == (u >= case.copy)[:, None]
    backup = rng.random((n, 3)) >= regime["backup_outage"]
    handoff = rng.uniform(0, PHASE["handoff_max_h"], (n, 3))
    return couple(data, case.copy, u), decisions(signals), backup, handoff


def stations(ready, lag, service, backup):
    """Equal-duration FCFS jobs. Sorted job i waits for i-2 with two servers."""
    if service == 0 or not backup.any():
        return clearance(ready, lag, service)
    order = np.argsort(np.where(ready, lag, np.inf), axis=1, kind="stable")
    arrival = np.take_along_axis(lag, order, axis=1)
    end = np.zeros_like(arrival, dtype=float)
    for parity in (0, 1):
        a = arrival[:, parity::2]
        prior = np.arange(a.shape[1])*service
        end[:, parity::2] = np.maximum.accumulate(a-prior, axis=1)+prior+service
    finish = np.zeros_like(end)
    np.put_along_axis(finish, order, end, axis=1)
    if not backup.all():
        finish[~backup] = clearance(ready[~backup], lag[~backup], service)
    return np.where(ready, finish, 0.)


def reassign(d, case, ready, second, handoff):
    """Return G6 owners and completed transfers using known second-shift capacity."""
    owners = np.broadcast_to(TERMINAL, (len(ready), 61)).copy()
    moved = np.zeros(len(ready), dtype=int)
    if not case.fits(d):
        return owners, moved
    eligible = ready & (second <= 2*d.window+1e-9)
    spare = eligible[:, SPARES].copy()
    clock = np.full(len(ready), P5["decision_hour"], float)
    requests = (np.diff(TERMINAL, prepend=-1) == 0) & ~eligible[:, TERMINAL]
    for r, slot in zip(*np.nonzero(requests & spare.any(axis=1)[:, None])):
        if not spare[r].any():
            continue
        j = spare[r].argmax()
        arrival = clock[r]+case.flight+case.scale*handoff[r, j]
        if arrival+case.return_h > d.window:
            continue
        owners[r, slot] = SPARES[j]
        spare[r, j] = False
        clock[r] = arrival+case.return_h
        moved[r] += 1
    return owners, moved


def simulate(strategy, binary, inputs, case, *, station_rule=None):
    data, enabled, backup, handoff = inputs
    d, losses = budget(strategy, binary)
    if d.energy+case.service*P4["service_kw"] > LIMIT_KWH:
        raise ValueError("unfunded clearance")
    n = len(handoff)
    live = np.ones((n, 1), bool)
    bad = np.zeros_like(live)
    lag = np.zeros(live.shape)
    bad_gens = np.zeros(n, int)
    stats = {k: np.zeros(n, int) for k in ("missed", "moved", "late_moves", "third_builds")}
    stats["binary"] = np.full(n, binary)
    for g, (gen, loss) in enumerate(zip(data.gens, losses, strict=True)):
        ready = live & ~gen.power[:, None]
        use = enabled[:, g] if strategy.banks == "dynamic" else np.full(n, d.third)
        hours = (d.hours - ((~use) & d.third)*EXTRA["hours"])[:, None]
        if g == 2 and not binary:
            owners, active, lag, moves = transport(d, case, live, gen.power, data.handoff)
            stats["moved"] = moves["moved"]
            # Keep the conservative G3 reservation when C is bypassed.
            source = np.take_along_axis(bad, owners, axis=1)
        else:
            parents = np.arange(len(loss))//(len(loss) if g == 0 else 2)
            if g < 3:
                active = ready[:, parents]
                source = bad[:, parents]
                lag = np.zeros(active.shape)
            else:
                if g == 5 and not binary:
                    parents = TERMINAL
                available = backup[:, g-3] & (strategy.stations == 2)
                if station_rule is None:
                    start = stations(ready, lag, case.service, available)
                else:
                    start = station_rule(ready, lag, case.service, g-3, stats)
                first = start+hours
                second = np.maximum(first, d.window)+hours
                if g == 5 and strategy.late and not binary:
                    if np.any(lag[ready] > P5["decision_hour"]):
                        raise RuntimeError("parent state unavailable at reassignment")
                    owners, stats["late_moves"] = reassign(d, case, ready, second, handoff)
                else:
                    owners = np.broadcast_to(parents, (n, len(parents)))
                # Jobs keep their original shift and slot draws when reassigned.
                sibling = np.diff(parents, prepend=-1) == 0
                end = np.where(sibling, np.take_along_axis(second, owners, axis=1),
                               np.take_along_axis(first, owners, axis=1))
                planned = np.take_along_axis(ready, owners, axis=1)
                active = planned & (end <= (6-g)*2*d.window+1e-9)
                stats["missed"] += (planned & ~active).sum(axis=1)
                lag = np.maximum(0., end-2*d.window)
                source = np.take_along_axis(bad, owners, axis=1)
        live, bad, built, _ = inspect_builds(d, data, g, loss, active, source,
                                             P3["inheritance"], enabled=use)
        stats["third_builds"] += built.sum(axis=1)*use
        if g == 0:
            first_two = live[:, :2].copy()
        bad_gens += bad.any(axis=1)
    short = (live & ~bad).sum(axis=1) < 50
    if station_rule is not None:
        stats["short"] = short
        stats["overlap"] = short & (bad_gens > 0)
    stats["joint"] = (bad_gens == 0) & ~short
    stats["repeated"] = bad_gens >= 2
    stats["bad"] = bad_gens > 0
    return first_two, stats


def evaluate(strategy, inputs, case):
    first, three = simulate(strategy, False, inputs, case)
    d, _ = budget(strategy, False)
    pressure = not case.fits(d) or (32//strategy.stations)*case.service > 2*(d.window-d.hours)
    if not strategy.switch or not pressure:
        return three
    other, binary = simulate(strategy, True, inputs, case)
    if not np.array_equal(first, other):
        raise RuntimeError("G1 decision history changed")
    choose = first.all(axis=1)
    return {k: np.where(choose, binary[k], v) for k, v in three.items()}
