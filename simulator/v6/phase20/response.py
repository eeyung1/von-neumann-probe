"""Realized protection at fixed spend on the Phase 19 production schedule."""
from dataclasses import replace
from functools import lru_cache

import numpy as np

from ..phase19.engine import ARM, BUDGET, MODES, allocation, evaluate, path, startups, subset

POLICY = (4, False)


@lru_cache(None)
def losses(binary, fraction):
    """Only the added G1–G4 effort is subject to diminishing returns."""
    if not 0 <= fraction <= 1:
        raise ValueError("fraction must be in [0, 1]")
    _, prior, _ = allocation(binary, 0, False)
    _, paid, _ = allocation(binary, *POLICY)
    result = list(paid)
    for g in range(4):
        if fraction == 0:
            result[g] = prior[g]
        elif fraction < 1:
            result[g] = prior[g]*(paid[g]/prior[g])**fraction
            result[g].setflags(write=False)
    return tuple(result)


def affected(data):
    """A path can change only where at least one potential build flips."""
    mask = np.zeros(len(data.handoff), bool)
    for binary in (True, False):
        for gen, old, target in zip(data.gens[:4], losses(binary, 0)[:4],
                                    losses(binary, 1)[:4], strict=True):
            u = gen.build[:, :len(old)]
            scale = gen.multiplier[:, None]
            mask |= ((u >= scale*target) & (u < scale*old)).any(axis=1)
    return mask


def adjusted(inputs, binary, fraction):
    # The frozen engine still tests U >= multiplier * paid_loss. A stricter
    # threshold can only add failures. Encode these on a private copy of U.
    data, *rest = inputs
    gens = list(data.gens)
    for g, loss in enumerate(losses(binary, fraction)[:4]):
        gen = gens[g]
        u = gen.build.copy()
        view = u[:, :len(loss)]
        view[view < gen.multiplier[:, None]*loss] = 0.
        gens[g] = replace(gen, build=u)
    return (replace(data, gens=gens), *rest)


def simulate(inputs, case, events, uniforms, boundary, carrier, fraction):
    """Re-evaluate both possible schedules, including changes of topology."""
    starts = startups(ARM, uniforms)
    first, joint, spent = path(True, adjusted(inputs, True, fraction), case, events,
                               starts, carrier, boundary, 0, POLICY)
    flex = ~first.all(axis=1)
    if flex.any():
        sub, draws = subset(inputs, events, flex)
        other = adjusted(sub, False, fraction)
        launch = tuple(x[flex] for x in starts)
    results = []
    for h in (0, 1, 20):
        bits = np.column_stack([joint[m] for m in MODES])
        cost = spent.copy()
        if flex.any():
            founder, out, cost[flex] = path(False, other, case, draws, launch, carrier,
                                             boundary[flex], h, POLICY)
            if not np.array_equal(first[flex], founder):
                raise RuntimeError("founder mismatch")
            bits[flex] = np.column_stack([out[m] for m in MODES])
        if cost.max()+(500 if h else 0) > BUDGET:
            raise RuntimeError("activation budget exceeded")
        results.append(bits)
    return np.stack(results, axis=1)


def paired(inputs, case, events, uniforms, boundary, carrier, fractions):
    """Run the original candidate directly, then replay all affected missions."""
    base = np.stack([np.column_stack([out[m] for m in MODES]) for _, out, _ in
                     evaluate(inputs, case, events, uniforms, boundary, carrier, POLICY)], axis=1)
    yield 1., base
    mask = affected(inputs[0])
    if mask.any():
        sub, draws = subset(inputs, events, mask)
    for fraction in fractions:
        bits = base.copy()
        if mask.any():
            bits[mask] = simulate(sub, case, draws, uniforms[:, mask], boundary[mask],
                                  carrier, fraction)
        yield fraction, bits
