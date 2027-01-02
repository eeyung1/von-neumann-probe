"""Synthetic common draws, causal dispatch and ancestry for the V6 pilot."""
from dataclasses import dataclass
from math import ceil, comb
from functools import cache

import numpy as np
from scipy.special import ndtr

from .design import (ALLOCATIONS, FAB_H, LIMIT_KW, PLAN, REPAIR_H,
                     REPAIR_KWH, SLOTS)


def factor(matrix):
    a = np.asarray(matrix, dtype=float)
    if (a.shape != (5, 5) or not np.isfinite(a).all() or
            not np.allclose(a, a.T) or not np.allclose(a.diagonal(), 1)):
        raise ValueError("invalid latent correlation matrix")
    try:
        return np.linalg.cholesky(a)
    except np.linalg.LinAlgError as error:
        raise ValueError("positive definite matrix required") from error


@dataclass
class Generation:
    power: np.ndarray
    depot: np.ndarray
    multiplier: np.ndarray
    reference: np.ndarray
    build: np.ndarray
    defect: np.ndarray
    votes: np.ndarray
    repair: tuple


def latent_states(innovations, transform, rho=0, scope="all"):
    """Stationary Gaussian drivers, optionally retaining only reference memory."""
    if not 0 <= rho <= 1 or scope not in ("all", "references"):
        raise ValueError("invalid persistence model")
    if rho == 0:
        return innovations @ transform.T
    if scope == "references":
        basis, _ = np.linalg.qr(transform[3:].T)
        memory = (innovations @ basis) @ basis.T
    else:
        memory = innovations.copy()
    residual = innovations - memory
    scale = np.sqrt(1-rho*rho)
    for g in range(1, memory.shape[1]):
        memory[:, g] = rho*memory[:, g-1] + scale*memory[:, g]
    return (residual + memory) @ transform.T


def draw(seed, block, n, regime, *, rho=0, scope="all"):
    if regime not in PLAN["regimes"]:
        raise ValueError("unknown dependence regime")
    rng = np.random.default_rng([seed, block])
    transform = factor(PLAN["shared_correlation"] if regime == "shared" else np.eye(5))
    latent = ndtr(latent_states(rng.standard_normal((n, 6, 5)), transform, rho, scope))
    lo, hi = PLAN["yield_loss_multiplier"]
    result = []
    for g, widths in enumerate(zip(*SLOTS.values())):
        shape = n, max(widths)
        u = latent[:, g]
        repair = () if g >= 2 else (
            rng.uniform(0, FAB_H, shape),
            rng.uniform(*PLAN["detection_hours"], shape),
            rng.uniform(*PLAN["delivery_hours"], shape),
            rng.uniform(*PLAN["salvage_fraction"], shape),
            rng.random(shape),
        )
        result.append(Generation(
            u[:, 0] < PLAN["power_loss"], u[:, 1] < PLAN["depot_loss"],
            hi - (hi-lo)*u[:, 2], u[:, 3:] < PLAN["permissive_reference"],
            rng.random(shape), rng.random(shape) < PLAN["candidate_defect"],
            rng.random((2, *shape)), repair))
    return result


def gates(gen, voters, diverse, *, defect=None):
    p = PLAN["vote_error"]
    error = sum(comb(voters, i)*p**i*(1-p)**(voters-i)
                for i in range(voters//2+1, voters+1))
    # Conditional on the references, independent votes within and across banks.
    a, b = (gen.votes < error) == (gen.defect if defect is None else defect)
    return ((a | gen.reference[:, 0, None])
            & (b | gen.reference[:, int(diverse), None]))


def eligible(live, topology, g):
    if g == 0:
        return np.repeat(live, SLOTS[topology][0], axis=1)
    if topology == "three" and g == 2:
        return np.arange(8) < 2*live.sum(axis=1, keepdims=True)
    children = np.repeat(live, 2, axis=1)
    if topology == "three" and g == 5:
        return np.delete(children, [15, 31, 47], axis=1)
    return children


def claim(d, hour, delay, travel, salvage, wait, available):
    """Return denial reason or the integer charge without looking at outcomes."""
    lost = PLAN["max_damaged_kg"] * (hour/FAB_H) * (1-salvage)
    rework = lost * PLAN["rework_kwh_per_kg"]
    kg = .01 + lost
    kwh = REPAIR_KWH + rework + travel*PLAN["dispatch_kw"]
    charge = ceil(max(kg/PLAN["reserve_unit_kg"], kwh/PLAN["reserve_unit_kwh"]))
    if charge > available:
        return "stock"
    if d.hours + delay + wait + travel + REPAIR_H + rework/LIMIT_KW > d.window:
        return "time"
    return charge


def dispatch(d, g, gen, failed, stock, counts):
    """Modify the current failures and debit stock even on unsuccessful repair."""
    rows, cols = np.nonzero(failed)
    hour, delay, travel, salvage, outcome = gen.repair
    shifts = cols if g == 0 else cols % 2
    detected = d.window*shifts + hour[rows, cols] + delay[rows, cols]
    # Each mission starts a generation with a free carrier. Every admitted
    # delivery (and repair) completes by the end of its own shift.
    free = np.zeros(len(stock))
    for k in np.lexsort((cols, detected, rows)):
        r, c = rows[k], cols[k]
        if gen.depot[r]:
            counts["depot"] += 1
            continue
        start = max(free[r], detected[k])
        wait = start - detected[k]
        counts["queued"] += int(wait > 0)
        charge = claim(d, hour[r, c], delay[r, c], travel[r, c],
                       salvage[r, c], wait, stock[r])
        if isinstance(charge, str):
            counts[charge] += 1
            continue
        stock[r] -= charge
        free[r] = start + travel[r, c]
        counts["spent"] += charge
        counts["attempts"] += 1
        if outcome[r, c] < PLAN["functional_recovery"]:
            failed[r, c] = False
            counts["restored"] += 1


@cache
def thresholds(d):
    return np.split(np.array(d.losses()), np.cumsum(d.slots)[:-1])


def evaluate(d, generations, acceptance=None, *, route=None, diagnostics=False):
    n = len(generations[0].power)
    live = np.ones((n, 1), dtype=bool)
    bad = np.zeros(n, dtype=bool)
    if diagnostics:
        bad_generations = np.zeros(n, dtype=np.int8)
    if route is not None and d.topology != "three":
        raise ValueError("G3 reassignment requires the three-child schedule")
    stock = np.full(n, d.units)
    counts = dict.fromkeys(("attempts", "restored", "stock", "time", "depot",
                            "queued", "spent", "power", "false_reject", "claims"), 0)
    for g, (gen, losses) in enumerate(zip(generations, thresholds(d), strict=True)):
        if g == 2 and route is not None:
            active = route(d, live, gen.power, counts)
        else:
            active = eligible(live, d.topology, g)
        width = active.shape[1]
        counts["power"] += int(np.count_nonzero(gen.power & active.any(axis=1)))
        active &= ~gen.power[:, None]
        failed = active & (gen.build[:, :width] < gen.multiplier[:, None]*losses)
        if g < 2:
            counts["claims"] += int(np.count_nonzero(failed))
            if d.units:
                if d.reserve != "pool":
                    stock.fill(ALLOCATIONS[d.reserve][g])
                dispatch(d, g, gen, failed, stock, counts)
            else:
                counts["stock"] = counts["claims"]
        built = active & ~failed
        passed = gates(gen, d.voters, d.diverse) if acceptance is None else acceptance[g]
        live = built & passed[:, :width]
        defect = gen.defect[:, :width]
        counts["false_reject"] += int(np.count_nonzero(built & ~live & ~defect))
        released = (live & defect).any(axis=1)
        bad |= released
        if diagnostics:
            bad_generations += released
    if diagnostics:
        counts["repeated_bad"] = int(np.count_nonzero(bad_generations >= 2))
    terminals = (live & ~defect).sum(axis=1)
    short = terminals < 50
    success = ~(bad | short)
    counts.update(short=int(short.sum()), bad=int(bad.sum()), joint=int(success.sum()))
    return success, counts
