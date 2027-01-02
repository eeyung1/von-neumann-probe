"""Finite first-stage choices under a common V5 hardware C envelope."""
from dataclasses import dataclass
from itertools import product
import json
from math import exp, fsum, isclose
from pathlib import Path

from simulator.v5 import anchors, core

ROOT = Path(__file__).resolve().parents[2] / "research/v6"
PLAN = json.loads((ROOT / "plan.json").read_text())
SLOTS = {"binary": (2, 4, 8, 16, 32, 64), "three": (3, 6, 8, 16, 32, 61)}
# One shared depot. g1/g2 allocations expire. Pool units follow actual claims.
ALLOCATIONS = {
    "none": (0, 0), "g1": (1, 0), "g2": (0, 1),
    "g1x2": (2, 0), "split": (1, 1), "g2x2": (0, 2), "pool": None,
}
LIMIT_H = int(core.MISSION_DEADLINE_HOURS)
LIMIT_KG = float(core.SLOT_MASS_KG)
LIMIT_KWH = float(core.SLOT_ENERGY_KWH)
LIMIT_KW = float(core.SHARED_SUPPLY_KW)
HARDWARE = core.hardware_budget(PLAN["hardware"])
MASS = float(HARDWARE["build_mass_kg"])
# Replace V5's embedded verification once, both on first and repair paths.
CHECK_ENERGY, CHECK_TIME = map(float, core.REPAIR_STAGE_INPUT[-1])
FAB_H = float(core.NOMINAL_BUILD_HOURS) - CHECK_TIME
FAB_KWH = float(HARDWARE["build_energy_kwh"]) - CHECK_ENERGY
REPAIR_H = float(core.REPAIR_HOURS) - CHECK_TIME
REPAIR_KWH = float(core.REPAIR_KWH) - CHECK_ENERGY
YIELDS = anchors.policy_yields("P2")
EFFORT = anchors.reserved_effort(YIELDS)


@dataclass(frozen=True)
class Design:
    topology: str
    voters: int
    diverse: bool
    reserve: str
    setup: float = 0

    def __post_init__(self):
        if not 0 <= self.setup <= EFFORT or (self.setup and self.topology != "three"):
            raise ValueError("invalid G3 routing charge")
        if self.topology not in SLOTS or self.voters not in (3, 5):
            raise ValueError("invalid topology or verifier size")
        if type(self.diverse) is not bool or self.reserve not in ALLOCATIONS:
            raise ValueError("invalid lineage or reserve")

    @property
    def name(self):
        suffix = f"-setup{self.setup:g}" if self.setup else ""
        return f"{self.topology}-{self.voters}-{'AB' if self.diverse else 'AA'}-{self.reserve}{suffix}"

    @property
    def slots(self):
        return SLOTS[self.topology]

    @property
    def shifts(self):
        return self.slots[0] + 10

    @property
    def window(self):
        return LIMIT_H / self.shifts

    @property
    def units(self):
        return 2 if self.reserve == "pool" else sum(ALLOCATIONS[self.reserve])

    @property
    def debit(self):
        return (self.units * PLAN["reserve_unit_effort"]
                + 2 * (self.voters-3) * PLAN["extra_voter_effort"]
                + self.diverse * PLAN["second_lineage_effort"] + self.setup)

    @property
    def mass(self):
        return MASS + self.diverse * PLAN["second_lineage_kg"]

    @property
    def hours(self):
        return FAB_H + CHECK_TIME*self.voters/5 + self.diverse*PLAN["second_lineage_hours"]

    @property
    def energy(self):
        return FAB_KWH + CHECK_ENERGY*self.voters/5 + self.diverse*PLAN["second_lineage_kwh"]

    def losses(self):
        """Reprice protection without moving a missing slot's yield elsewhere."""
        # Preserve seven protected ordinals. Redistribute the residual effort
        # uniformly across terminals after funding ordinary intermediate builds.
        early = sum(self.slots[:2])
        last = self.slots[-1]
        planned = [anchors.slot_effort(y) for y in YIELDS[:126-last]]
        remaining = EFFORT - fsum(planned)
        planned += [remaining / last] * last
        for i in range(early):
            planned[i] -= self.debit / early
        if min(planned) < 0 or not isclose(fsum(planned)+self.debit, EFFORT, abs_tol=1e-10,
                                           rel_tol=0):
            raise ValueError("unfunded design")
        return tuple((1-anchors.BASELINE_YIELD) * exp(-anchors.BETA*x) for x in planned)

    def validate(self):
        self.losses()
        if sum(self.slots) != 126 or self.hours > self.window:
            raise ValueError("infeasible schedule")
        if self.mass + self.units*PLAN["reserve_unit_kg"] > LIMIT_KG or (
                self.energy + self.units*PLAN["reserve_unit_kwh"] > LIMIT_KWH):
            raise ValueError("recovery reservation exceeds slot cap")
        if max(FAB_KWH/FAB_H, CHECK_ENERGY/CHECK_TIME, PLAN["dispatch_kw"],
               PLAN["second_lineage_kwh"]/PLAN["second_lineage_hours"],
               *(float(k) for _, _, k in core.REPAIR_STAGES)) > LIMIT_KW:
            raise ValueError("overloaded workshop")


def designs():
    for args in product(SLOTS, (3, 5), (False, True), ALLOCATIONS):
        design = Design(*args)
        design.validate()
        yield design
