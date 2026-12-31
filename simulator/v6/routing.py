"""Phase 2 G3 assignments. Price only transfers that fit an empty second shift."""
from dataclasses import dataclass
import json
from math import isfinite

import numpy as np

from .design import LIMIT_KG, LIMIT_KW, LIMIT_KWH, ROOT

PHASE = json.loads((ROOT / "phase2-plan.json").read_text())
OWNERS = np.array(PHASE["g3_owners"])
if (OWNERS.shape != (8,) or not np.array_equal(OWNERS[:6], np.arange(6))
        or len(set(OWNERS[6:])) != 2 or not set(OWNERS[6:]) <= set(range(6))):
    raise ValueError("invalid G3 round assignment")
SPARE = np.bincount(OWNERS, minlength=6) == 1


@dataclass(frozen=True)
class Routing:
    """None keeps the fixed assignment, zero provides free reassignment."""
    scale: float | None
    handoff: np.ndarray

    def __post_init__(self):
        if self.scale is not None and (not isfinite(self.scale) or self.scale < 0):
            raise ValueError("invalid transfer price")
        if not np.all((self.handoff >= 0) & (self.handoff <= PHASE["handoff_max_h"])):
            raise ValueError("invalid handoff duration")

    def __call__(self, d, live, outage, counts):
        assigned = live[:, OWNERS]
        if self.scale is None:
            return assigned
        if self.handoff.shape != assigned.shape:
            raise ValueError("one handoff draw per potential G3 slot required")
        kg = self.scale * PHASE["transfer_kg"]
        kwh = self.scale * PHASE["transfer_kwh"]
        kw = PHASE["transfer_kw"]
        if not 0 < kw <= LIMIT_KW:
            raise ValueError("invalid transfer power")
        # Every spare has the same capacity and can take any orphan once.
        spare = live[:, SPARE].sum(axis=1)
        orphan = ~assigned & (live.any(axis=1) & ~outage)[:, None]
        rows, slots = np.nonzero(orphan)
        counts.update(orphaned=len(rows), redirected=0, capacity_denied=0,
                      resource_denied=0, time_denied=0, transfer_h=0.0)
        for r, slot in zip(rows, slots):
            duration = kwh/kw + self.scale*self.handoff[r, slot]
            if spare[r] == 0:
                counts["capacity_denied"] += 1
            elif d.mass + kg > LIMIT_KG or d.energy + kwh > LIMIT_KWH:
                counts["resource_denied"] += 1
            elif d.hours + duration > d.window:
                counts["time_denied"] += 1
            else:
                assigned[r, slot] = True
                spare[r] -= 1
                counts["redirected"] += 1
                counts["transfer_h"] += float(duration)
        counts["transfer_kg"] = counts["redirected"] * kg
        counts["transfer_kwh"] = counts["redirected"] * kwh
        return assigned
