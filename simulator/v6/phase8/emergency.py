"""Emergency station dispatch, resource reservation and G1 forecast."""
from dataclasses import dataclass
from functools import cache
import json
from math import comb
from itertools import product

import numpy as np
from scipy.special import betaincinv
from scipy.stats import binom

from ..adaptive import Strategy, budget, stations
from ..capacity import Layout, P6, ROOT
from ..design import LIMIT_KG, LIMIT_KW, LIMIT_KWH
from ..logistics import P4
from ..phase7.study import PLAN7

DIR = ROOT/"phase8"
PLAN8 = json.loads((DIR/"plan.json").read_text())
E = PLAN8["emergency"]
MODES = ("two", "one", "mixed", "island")


@dataclass(frozen=True)
class Policy(Strategy):
    modules: int = 0

    @property
    def charge(self):
        return super().charge + self.modules*E["effort"]


@cache
def provision(m):
    if m not in PLAN8["modules"]:
        raise ValueError("unknown layout")
    base = Layout(1, 0).reservation()
    kg = round(base["kg"] + m*E["mass_kg"], 8)
    kwh = round(base["kwh"] + m*E["energy_kwh"], 8)
    usage = E["startup_hours"]*E["startup_kw"] + E["clearances"]*2.5*P4["service_kw"]
    if (kg > LIMIT_KG or kwh > LIMIT_KWH or usage > E["energy_kwh"]
            or max(E["startup_kw"], P4["service_kw"]) > LIMIT_KW):
        raise ValueError("station resources exceeded")
    policy = Policy(f"emergency{m}", "dynamic", 2, True, True, m)
    for binary in (False, True):
        budget(policy, binary)
    return policy, dict(kg=kg, kwh=kwh, max_draw_per_module_kwh=usage)


def station_mix(p, r, c, loss, m):
    """Unconditional configuration weights. Missing mass has zero success."""
    zero = (1-c)*p*r + c*min(p, r)
    one = max(0., p+r-2*zero)
    two = max(0., 1-p-r+zero)
    up = 1-E["failure"]
    available = [(1-loss)*comb(m, j)*up**j*(1-up)**(m-j) for j in range(m+1)]
    available[0] += loss
    return (two, one*available[0], one*sum(available[1:]), zero*sum(available[2:]))


def corners(p):
    r = set(PLAN7["primary_outage"])
    if min(r) < p < max(r):
        r.add(p)
    return product(sorted(r), PLAN7["coupling"], E["common_loss"])


def risk(p, m):
    return max(1-two-mixed-island for two, _, mixed, island in
               (station_mix(p, r, c, loss, m) for r, c, loss in corners(p)))


@cache
def rule(m, quantile, alarm):
    n = P6["history"]
    posterior = betaincinv(np.arange(n+1)+1, n-np.arange(n+1)+1, quantile)
    risks = [risk(min(1., float(x)-min(PLAN7["bias"])), m) for x in posterior]
    if min(np.diff(risks)) < -1e-12:
        raise ValueError("nonmonotone trigger")
    return next((i for i, x in enumerate(risks) if x >= alarm), n+1)


def trigger(q, cutoff):
    return float(binom.sf(cutoff-1, P6["history"], q))


def island_queue(ready, lag, emergency, normal):
    """FCFS with one or two delayed, capacity-limited servers, up to two servers total."""
    n, width = ready.shape
    order = np.argsort(np.where(ready, lag, np.inf), kind="stable", axis=1)
    arrival = np.take_along_axis(lag, order, axis=1)
    free = np.zeros((n, 2))
    limits = np.full((n, 2), width, int)
    free[:, 1] = E["startup_hours"]
    limits[:, 1] = E["clearances"]
    free[emergency == 2, 0] = E["startup_hours"]
    limits[emergency == 2, 0] = E["clearances"]
    free[(emergency == 1) & (normal == 0), 0] = np.inf
    finish = np.zeros((n, width))
    rows = np.arange(n)
    for j in range(width):
        lane = (free[:, 1] < free[:, 0]).astype(int)
        end = np.maximum(free[rows, lane], arrival[:, j])+2.5
        limits[rows, lane] -= 1
        free[rows, lane] = np.where(limits[rows, lane] > 0, end, np.inf)
        finish[rows, j] = end
    result = np.empty_like(finish)
    np.put_along_axis(result, order, finish, axis=1)
    return np.where(ready, result, 0.)


@dataclass
class Router:
    backup: np.ndarray
    normal: np.ndarray
    emergency: np.ndarray

    def __call__(self, ready, lag, service, stage, stats):
        if service != 2.5:
            raise ValueError("unexpected service duration")
        if stage < 2:
            return stations(ready, lag, service, self.backup[:, stage])
        active = ready.any(axis=1)
        start = stations(ready, lag, service, self.normal == 2)
        use = active & (self.emergency > 0)
        if use.any():
            start[use] = island_queue(ready[use], lag[use], self.emergency[use], self.normal[use])
        blocked = (self.normal == 0) & ~use
        start[blocked] = np.where(ready[blocked], np.inf, 0.)
        stats["emergency_missions"] = use
        return start
