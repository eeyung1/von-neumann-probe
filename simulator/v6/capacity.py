"""Phase 6. Forecast first, then dispatch against observed module availability."""
from dataclasses import dataclass
from itertools import product
import json
from math import floor

import numpy as np

from .adaptive import P5, Strategy, budget, simulate, stations
from .design import LIMIT_KG, LIMIT_KW, LIMIT_KWH, ROOT
from .lineage import Policy

P6 = json.loads((ROOT/"phase6-plan.json").read_text())
HOT, COLD = P6["hot"], P6["standby"]
FOUNDER = Policy("carry", "ABC").hardware


@dataclass(frozen=True)
class Layout:
    hot: int
    cold: int

    def __post_init__(self):
        if self.hot not in (0, 1, 2) or self.cold not in (0, 1) or self.cold > self.hot:
            raise ValueError("bad module count")

    @property
    def name(self):
        return f"hot{self.hot}_cold{self.cold}"

    def cost(self, key):
        return self.hot*HOT[key] + self.cold*COLD[key]

    def reservation(self):
        kg = round(FOUNDER.mass+self.cost("kg"), 8)
        kwh = round(FOUNDER.energy+self.cost("kwh"), 8)
        feasible = kg <= LIMIT_KG and kwh <= LIMIT_KWH
        if self.cold:
            feasible &= (0 < COLD["start_kw"] <= LIMIT_KW and
                         3*COLD["start_h"]*COLD["start_kw"] <= COLD["kwh"])
        return dict(kg=kg, kwh=kwh, feasible=feasible)


def layouts():
    return [Layout(h, c) for h, c in product(range(3), range(2)) if h or not c]


@dataclass(frozen=True)
class Provisioned(Strategy):
    layout: Layout = Layout(1, 0)

    @property
    def charge(self):
        return self.layout.cost("effort")+P5["monitor_effort"]+P5["reroute_effort"]


def capacity(delay, service):
    """Optimistic terminal count conditional on power. Infinity means no auxiliary."""
    if service <= 0:
        raise ValueError("positive service duration required")
    available = 2*(FOUNDER.window-FOUNDER.hours)
    primary = floor(available/service)
    extra = np.floor(np.maximum(available-delay, 0)/service).astype(int)
    return np.minimum(61, 32+primary+extra)


def availability(layout, u, p, fraction):
    """Return auxiliary opening delays and cold attempts, with paired first hot state."""
    if not 0 <= p <= 1 or not 0 <= fraction <= 1:
        raise ValueError("invalid availability law")
    common = fraction*p
    residual = (p-common)/(1-common) if common < 1 else 0
    shock = u[..., 0] < common
    hot = (u[..., 0] >= p) & (layout.hot > 0)
    if layout.hot == 2:
        hot |= ~shock & (u[..., 1] >= residual)
    attempt = ~hot & bool(layout.cold)
    started = attempt & ~shock & (u[..., 2] >= COLD["failure"])
    return np.where(hot, 0., np.where(started, COLD["start_h"], np.inf)), attempt


def forecast(layout, history, p, fraction, service):
    delays, _ = availability(layout, history, p, fraction)
    insufficient = (capacity(delays, service) < 50).sum(axis=1)
    return (insufficient+1)/(history.shape[1]+2)


def delayed_queue(ready, lag, service, delay):
    """Absolute readiness times relative to this generation's opening."""
    order = np.argsort(np.where(ready, lag, np.inf), axis=1, kind="stable")
    arrivals = np.take_along_axis(lag, order, axis=1)
    early, late = np.zeros(len(delay)), delay
    end = np.empty_like(arrivals, dtype=float)
    for j in range(arrivals.shape[1]):
        finish = np.maximum(arrivals[:, j], early)+service
        end[:, j] = finish
        early, late = np.minimum(late, finish), np.maximum(late, finish)
    result = np.empty_like(end)
    np.put_along_axis(result, order, end, axis=1)
    return np.where(ready, result, 0.)


@dataclass
class Dispatch:
    delays: np.ndarray
    attempts: np.ndarray

    def __call__(self, ready, lag, service, stage, stats):
        delay = self.delays[:, stage]
        active = ready.any(axis=1)
        attempt = active & self.attempts[:, stage]
        started = attempt & np.isfinite(delay)
        for key, flag in (("attempts", attempt), ("starts", started)):
            stats[key] = stats.get(key, 0)+flag.astype(int)
        if stage == 2:
            stats["g6_unavailable"] = ~np.isfinite(delay)
            stats["g6_starts"] = started
        result = stations(ready, lag, service, delay == 0)
        if started.any():
            result[started] = delayed_queue(ready[started], lag[started], service, delay[started])
        return result


def primitive_draws(seed, block, size, observations):
    # Recreate stream 4's raw backup uniforms after the diagnostic draws.
    rng = np.random.default_rng([seed, block, 4])
    rng.random((size, 6))
    actual = np.random.default_rng([seed, block, 5]).random((size, 3, 3))
    actual[..., 0] = rng.random((size, 3))
    history = np.random.default_rng([seed, block, 6]).random((size, observations, 3))
    return history, actual


def alternatives(layout, inputs, case, draws, p, fraction, cutoffs):
    if not layout.reservation()["feasible"]:
        raise ValueError("founder budget exceeded")
    history, actual = draws
    risk = forecast(layout, history, p, fraction, case.service)
    controller = Dispatch(*availability(layout, actual, p, fraction))
    policy = Provisioned(layout.name, "dynamic", 1+int(layout.hot > 0), True, True, layout)
    first, three = simulate(policy, False, inputs, case, station_rule=controller)
    pressure = (not case.fits(FOUNDER) or
                capacity(0. if layout.hot else np.inf, case.service) < 50)
    binary = None
    for cutoff in cutoffs:
        choose = first.all(axis=1) & (pressure | (risk >= cutoff))
        if choose.any():
            if binary is None:
                other, binary = simulate(policy, True, inputs, case, station_rule=controller)
                if not np.array_equal(other, first):
                    raise RuntimeError("different pre-decision history")
            row = {k: np.where(choose, binary[k], v) for k, v in three.items()}
        else:
            row = three.copy()
        row["forecast_numerator"] = np.rint(risk*(history.shape[1]+2)).astype(int)
        yield cutoff, row
