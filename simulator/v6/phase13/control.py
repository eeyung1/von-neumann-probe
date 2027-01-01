"""Causal, energy-limited decisions with pre-positioned activation reserves."""
import json

import numpy as np

from research.v6.phase10.isolation.check import resources
from ..capacity import ROOT
from ..phase11.workshops import Fleet
from ..phase12.engine import observe

DIR = ROOT/"phase13"
PLAN = json.loads((DIR/"plan.json").read_text())
BUDGET = round(resources()["unallocated_kwh"]*1000)
RESERVES = PLAN["available_reserves"]
MULT = PLAN["reserve_multiplier"]
ACTIONS = ("eager", "half", "hold", "one", "both")


def orders(action, eligible, spare, funds):
    """Return paid ordinary attempts and reserve activations in price units."""
    if action not in ACTIONS:
        raise ValueError("unknown commissioning action")
    request = {"one": 1, "both": 2}.get(action, 0)
    start = np.minimum(np.minimum(request, spare), funds//MULT)
    normal = np.minimum(eligible, funds-MULT*start)
    if action == "half":
        normal = (normal+1)//2
    if action == "hold":
        normal = np.zeros_like(normal)
    return normal, start


class Controller(Fleet):
    def __init__(self, policy, n, cost, prepaid):
        if policy.initial != 1 or type(cost) is not int or cost <= 0:
            raise ValueError("one founder and a positive integer price required")
        if type(prepaid) is not int or not 0 <= prepaid <= RESERVES or prepaid*MULT*cost > BUDGET:
            raise ValueError("invalid reserve purchase")
        super().__init__(policy, n)
        self.active += prepaid
        self.cost = cost
        self.spare = np.full(n, RESERVES-prepaid)
        self.balance = np.full(n, BUDGET-prepaid*MULT*cost)
        self.paid = np.zeros(n, int)
        self.changed = np.zeros(n, int)

    def step(self, binary, g, live, lag, event, table, force=None):
        key, credits = observe(self, binary, g, live, lag)
        # Credits and active/pending counts fit the Phase 12 base-66 key.
        # At most 32 pair attempts plus two spare activations per mission.
        key = (key*(RESERVES+1)+self.spare)*(BUDGET+1)+self.balance
        funds = self.balance//self.cost
        pairs = credits//2
        normal, start = orders("eager", pairs, self.spare, funds)
        if force is not None:
            normal, start = orders(force, pairs, self.spare, funds)
        else:
            for action, states in table.items():
                hit = np.isin(key, states, kind="sort")
                if hit.any():
                    normal[hit], start[hit] = orders(action, pairs[hit], self.spare[hit], funds[hit])
        normal[self.destroyed] = 0
        start[self.destroyed] = 0
        self.changed += ~self.destroyed & ((start > 0) | (normal < np.minimum(pairs, funds)))
        # Pay before observing successes, delay, retention or shared loss.
        self.paid += normal
        self.balance -= (normal+MULT*start)*self.cost
        self.spare -= start
        bank = credits-2*normal
        # Present only the chosen pairs to the frozen transition. Register
        # late children once, as credits at the following boundary.
        self.credit = 2*normal
        self.deferred.fill(0)
        super().advance(live & (lag > 0), lag, event)
        self.credit = np.where(self.destroyed, 0, bank)
        self.active += np.where(self.destroyed, 0, start)
        if (self.balance < 0).any() or (self.spare < 0).any():
            raise RuntimeError("overdrawn activation budget")
        return key
