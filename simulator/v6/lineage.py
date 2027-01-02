"""Phase 3 causal inheritance and transport under a fixed mission deadline."""
from collections import Counter
from dataclasses import dataclass
from itertools import product
import json
from math import comb, isfinite

import numpy as np
from scipy.special import ndtr

from .design import Design, LIMIT_KG, LIMIT_KW, LIMIT_KWH, PLAN, ROOT
from .mission import draw, gates, thresholds
from .routing import OWNERS, PHASE, SPARE

P3 = json.loads((ROOT / "phase3-plan.json").read_text())
EXTRA = P3["third_bank"]
MODES = ("binary", "fixed", "strict", "carry")
BANKS = ("AA", "AB", "ABC")


@dataclass(frozen=True)
class Hardware(Design):
    third: bool = False

    @property
    def debit(self):
        return super().debit + self.third*EXTRA["effort"]

    @property
    def mass(self):
        return super().mass + self.third*EXTRA["kg"]

    @property
    def energy(self):
        return super().energy + self.third*EXTRA["kwh"]

    @property
    def hours(self):
        return super().hours + self.third*EXTRA["hours"]


@dataclass(frozen=True)
class Policy:
    mode: str
    banks: str

    @property
    def name(self):
        return f"{self.mode}_{self.banks}"

    @property
    def hardware(self):
        if self.mode not in (*MODES, "parallel") or self.banks not in BANKS:
            raise ValueError("unknown policy")
        setup = P3["routing_effort"] if self.mode in ("strict", "carry", "parallel") else 0
        return Hardware("binary" if self.mode == "binary" else "three",
                        5, self.banks != "AA", "none", setup, self.banks == "ABC")


def policies():
    return [Policy(m, b) for m, b in product(MODES, BANKS)]


@dataclass
class Sample:
    gens: list
    inherit: list
    third_error: list
    third_open: np.ndarray
    handoff: np.ndarray


def sample(seed, block, n, rho):
    gens = draw(seed, block, n, "shared", rho=rho)
    handoff = np.random.default_rng([seed, block, 1]).uniform(
        0, PHASE["handoff_max_h"], (n, 8))
    rng = np.random.default_rng([seed, block, 2])
    z = rng.standard_normal((n, 6))
    for g in range(1, 6):
        z[:, g] = rho*z[:, g-1] + np.sqrt(1-rho*rho)*z[:, g]
    p = PLAN["vote_error"]
    error = sum(comb(5, i)*p**i*(1-p)**(5-i) for i in range(3, 6))
    return Sample(gens, [rng.random(g.build.shape) for g in gens],
                  [rng.random(g.build.shape) < error for g in gens],
                  ndtr(z) < PLAN["permissive_reference"], handoff)


def dispatch(d, mode, live, outage, handoff, scale, stats, allowed=None, trace=None):
    """Return actual parent IDs, active slots and completion lag at the G4 boundary."""
    owners = np.broadcast_to(OWNERS, (len(live), 8)).copy()
    active = live[:, OWNERS] & ~outage[:, None]
    lag = np.zeros(active.shape)
    if mode == "fixed":
        return owners, active, lag
    kg, kwh = scale*PHASE["transfer_kg"], scale*PHASE["transfer_kwh"]
    kw = PHASE["transfer_kw"]
    if not 0 < kw <= LIMIT_KW:
        raise ValueError("invalid carrier power")
    slack = d.window-d.hours
    limit = slack * (7 if mode == "carry" else 1)
    free = np.zeros(len(live))
    spare = live & SPARE
    orphan = ~active & (live.any(axis=1) & ~outage)[:, None]
    if trace is not None:
        trace.update(orphan=orphan, spare=spare.sum(axis=1))
    rows, slots = np.nonzero(orphan)
    stats["requests"] += len(rows)
    for r, j in zip(rows, slots):
        if not spare[r].any():
            stats["no_spare"] += 1
            continue
        if d.mass+kg > LIMIT_KG or d.energy+kwh > LIMIT_KWH:
            stats["resource_denied"] += 1
            continue
        wait = free[r] if mode != "parallel" else 0
        finish = wait + kwh/kw + scale*handoff[r, j]
        stats["queued"] += int(wait > 0)
        if finish > limit or (allowed is not None and not allowed[r, j]):
            stats["late_denied"] += 1
            continue
        parent = spare[r].argmax()
        spare[r, parent] = False
        owners[r, j] = parent
        active[r, j] = True
        lag[r, j] = max(0., finish-slack)
        free[r] = finish
        stats["moved"] += 1
        stats["wait_h"] += float(wait)
    return owners, active, lag


def child_lag(parent_lag, slack):
    """Lag at the next generation opening after two sequential shifts."""
    first = np.maximum(0., parent_lag-slack)
    second = np.maximum(0., first-slack)
    return first, second


def inspect_builds(d, data, g, loss, active, source, inheritance, *, enabled=None):
    """Inspect the combined intrinsic and inherited state of completed builds."""
    gen = data.gens[g]
    w = len(loss)
    built = active & (gen.build[:, :w] >= gen.multiplier[:, None]*loss)
    inherited = source & (data.inherit[g][:, :w] < inheritance)
    defect = gen.defect.copy()
    defect[:, :w] |= inherited
    passed = gates(gen, 5, d.diverse, defect=defect)
    if d.third:
        third_passed = (defect == data.third_error[g]) | data.third_open[:, g, None]
        if enabled is not None:
            third_passed |= ~enabled[:, None]
        passed &= third_passed
    live = built & passed[:, :w]
    bad = live & defect[:, :w]
    return live, bad, built, inherited


def run_policy(policy, data, scale, inheritance, *, allowed=None, trace=None):
    if not isfinite(scale) or scale < 0 or not 0 <= inheritance <= 1:
        raise ValueError("bad scale or inheritance probability")
    d = policy.hardware
    d.validate()
    if d.third and EXTRA["kwh"]/EXTRA["hours"] > LIMIT_KW:
        raise ValueError("invalid third bank power")
    n = len(data.handoff)
    live = np.ones((n, 1), dtype=bool)
    bad = np.zeros_like(live)
    lag = np.zeros(live.shape)
    bad_gens = np.zeros(n, dtype=int)
    stats = Counter()
    for g, (gen, loss) in enumerate(zip(data.gens, thresholds(d), strict=True)):
        w = len(loss)
        if g == 2 and d.topology == "three":
            owners, active, lag = dispatch(d, policy.mode, live, gen.power,
                                           data.handoff, scale, stats, allowed, trace)
            source = np.take_along_axis(bad, owners, axis=1)
        else:
            parents = np.arange(w)//(w if g == 0 else 2)
            if g == 5 and d.topology == "three":
                parents = np.delete(np.arange(64)//2, [15, 31, 47])
            active = live[:, parents] & ~gen.power[:, None]
            source = bad[:, parents]
            if g >= 3 and policy.mode == "carry":
                _, second = child_lag(lag, d.window-d.hours)
                stats[f"delayed_G{g+1}"] += int(np.count_nonzero(
                    (lag > 0) & live & ~gen.power[:, None]))
                # First siblings have a full extra shift before the next opening.
                # Even the largest admitted lag is less than one shift.
                lag = np.zeros(active.shape)
                siblings = np.diff(parents, prepend=-1) == 0
                lag[:, siblings] = second[:, parents[siblings]]
                if g == 5 and np.any(lag > 1e-8):
                    raise RuntimeError("mission deadline exceeded")
        live, bad, built, inherited = inspect_builds(
            d, data, g, loss, active, source, inheritance)
        bad_gens += bad.any(axis=1)
        stats["inherited_builds"] += int(np.count_nonzero(built & inherited))
        stats["inherited_releases"] += int(np.count_nonzero(bad & inherited))
    success = (bad_gens == 0) & ((live & ~bad).sum(axis=1) >= 50)
    repeat = bad_gens >= 2
    stats.update(joint=int(success.sum()), repeated=int(repeat.sum()),
                 any_bad=int(np.count_nonzero(bad_gens)))
    return success, repeat, stats
