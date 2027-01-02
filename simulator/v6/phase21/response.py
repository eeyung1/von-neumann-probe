"""Replay production paths under uneven G1–G4 gains and a steeper G6 loss curve."""
from dataclasses import replace
from functools import lru_cache

import numpy as np

from ..phase19.engine import ARM, BUDGET, MODES, allocation, anchors, evaluate, path, startups, subset
from ..phase20.response import POLICY, losses


@lru_cache(None)
def thresholds(binary, response, penalty):
    """Change realized losses only. The planned debit stays at its original price."""
    if len(response) != 4 or not np.isfinite(penalty) or not 1 <= penalty <= 1.15:
        raise ValueError("invalid response or terminal penalty")
    old = allocation(binary, 0, False)[1]
    paid = allocation(binary, *POLICY)[1]
    terminal = paid[5]*(paid[5]/old[5])**(penalty-1)
    if np.any(terminal > 1-anchors.BASELINE_YIELD):
        raise ValueError("terminal yield below unprotected anchor")
    terminal.setflags(write=False)
    early = tuple(losses(binary, r)[g] for g, r in enumerate(response))
    return (*early, paid[4], terminal)


def flips(data, binary, response, penalty):
    """Identify new failures even on slots that might never become active."""
    paid = allocation(binary, *POLICY)[1]
    for g, loss in enumerate(thresholds(binary, response, penalty)):
        if loss is paid[g] or (g == 5 and penalty == 1):
            continue
        gen = data.gens[g]
        u = gen.build[:, :len(loss)]
        scale = gen.multiplier[:, None]
        yield g, (u >= scale*paid[g]) & (u < scale*loss)


def adjusted(inputs, binary, response, penalty):
    data, *rest = inputs
    gens = list(data.gens)
    for g, changed in flips(data, binary, response, penalty):
        gen = gens[g]
        u = gen.build.copy()
        u[:, :changed.shape[1]][changed] = 0.
        gens[g] = replace(gen, build=u)
    return (replace(data, gens=gens), *rest)


def simulate(inputs, case, events, uniforms, boundary, carrier, response, penalty):
    """Apply the correct loss schedule on each continuation of the same mission."""
    starts = startups(ARM, uniforms)
    binary = adjusted(inputs, True, response, penalty)
    first, regular, spent = path(True, binary, case, events, starts, carrier, boundary, 0, POLICY)
    outcomes = np.repeat(np.column_stack([regular[m] for m in MODES])[:, None, :], 3, axis=1)
    if spent.max()+500 > BUDGET:
        raise RuntimeError("activation budget exceeded")
    flex = ~first.all(axis=1)
    if flex.any():
        sub, draws = subset(inputs, events, flex)
        other = adjusted(sub, False, response, penalty)
        launch = tuple(x[flex] for x in starts)
        for j, h in enumerate((0, 1, 20)):
            founder, out, cost = path(False, other, case, draws, launch, carrier, boundary[flex], h, POLICY)
            if not np.array_equal(first[flex], founder) or cost.max()+(500 if h else 0) > BUDGET:
                raise RuntimeError("founder or activation ledger mismatch")
            outcomes[flex, j] = np.column_stack([out[m] for m in MODES])
    return outcomes


def paired(inputs, case, events, uniforms, boundary, carrier, profiles, penalties):
    """Each early profile is compared with full response at the same terminal cost."""
    full = (1.,)*4
    reference = np.stack([np.column_stack([out[m] for m in MODES]) for _, out, _ in
                          evaluate(inputs, case, events, uniforms, boundary, carrier, POLICY)], axis=1)

    def affected(response, penalty):
        mask = np.zeros(len(boundary), bool)
        for binary in (True, False):
            for _, changed in flips(inputs[0], binary, response, penalty):
                mask |= changed.any(axis=1)
        return mask

    def replay(base, mask, response, penalty):
        bits = base.copy()
        if mask.any():
            sub, draws = subset(inputs, events, mask)
            bits[mask] = simulate(sub, case, draws, uniforms[:, mask], boundary[mask],
                                  carrier, response, penalty)
        return bits

    for price, penalty in penalties.items():
        base = reference if penalty == 1 else replay(reference, affected(full, penalty), full, penalty)
        for name, profile in profiles.items():
            response = tuple(profile)
            # Terminal thresholds are identical to this price's reference
            # unless the founder changes schedule, which requires an early flip.
            bits = base if response == full else replay(base, affected(response, 1.), response, penalty)
            yield name, price, bits
