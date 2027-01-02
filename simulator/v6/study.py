"""Finite-policy sample-average optimization followed by a fresh paired check."""
from collections import Counter

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp

from simulator.v5.estimates import lower, paired
from .design import Design, PLAN, designs
from .mission import draw, evaluate, gates


COMPARATOR = Design("binary", 5, False, "none")


def sample(choices, seed, n, compare=None):
    if n < 1:
        raise ValueError("positive sample required")
    choices = list(dict.fromkeys(choices))
    for d in choices:
        d.validate()
    scores = {}
    pairs = {}
    for regime in PLAN["regimes"]:
        totals = {d.name: Counter() for d in choices}
        wins = losses = 0
        for block, start in enumerate(range(0, n, PLAN["block"])):
            gens = draw(seed, block, min(PLAN["block"], n-start), regime)
            banks = {}
            results = {}
            for d in choices:
                key = d.voters, d.diverse
                if key not in banks:
                    banks[key] = [gates(gen, *key) for gen in gens]
                results[d], counts = evaluate(d, gens, banks[key])
                totals[d.name].update(counts)
            if compare:
                a, b = (results[d] for d in compare)
                wins += int(np.count_nonzero(a & ~b))
                losses += int(np.count_nonzero(b & ~a))
        scores[regime] = {k: dict(c, rate=c["joint"]/n) for k, c in totals.items()}
        if compare:
            pairs[regime] = (wins, losses)
    return scores, pairs


def choose(choices, scores, n):
    """Binary choice per policy and an integer floor on regime success counts."""
    ordered = sorted(choices, key=lambda d: (d.debit, d.name))
    size = len(ordered)
    matrix = np.array([[scores[r][d.name]["joint"] for d in ordered]
                       for r in PLAN["regimes"]])
    if not size or n < 1 or np.any((matrix < 0) | (matrix > n)):
        raise ValueError("invalid training counts")
    # min rank - (size+1)*floor, such that a single success outranks any tie.
    problem = milp(
        c=np.r_[np.arange(size), -(size+1)], integrality=1,
        bounds=Bounds(0, np.r_[np.ones(size), n]),
        constraints=[
            LinearConstraint(np.r_[np.ones(size), 0], 1, 1),
            LinearConstraint(np.c_[matrix, -np.ones(len(matrix))], 0, np.inf),
        ], options={"mip_rel_gap": 0.0})
    if not problem.success:
        raise RuntimeError(problem.message)
    best = int(np.argmax(problem.x[:-1]))
    worst = matrix.min(axis=0)
    if best != int(np.argmax(worst)) or abs(problem.x[-1]-worst[best]) > 1e-6:
        raise RuntimeError("MILP and full policy enumeration disagree")
    return ordered[best], int(worst[best])


def run():
    seed, fresh = PLAN["training_seed"], PLAN["check_seed"]
    if seed == fresh:
        raise ValueError("check must use a fresh seed")
    n, m = PLAN["training_n"], PLAN["check_n"]
    choices = list(designs())
    train, _ = sample(choices, seed, n)
    selected, floor = choose(choices, train, n)
    pair = (selected, COMPARATOR)
    check, counts = sample(pair, fresh, m, compare=pair)
    # One lower joint rate and two discordant-pair tails per regime.
    alpha = .05 / (3 * len(check))
    limits = {}
    for regime, (wins, losses) in counts.items():
        a, b = (check[regime][d.name]["joint"] for d in pair)
        if wins-losses != a-b:
            raise RuntimeError("pair counts do not reconcile")
        limits[regime] = dict(selected_lower=lower(a, m, alpha),
                              **paired(wins, losses, m, alpha))
    return dict(plan=PLAN, selected=selected.name, comparator=COMPARATOR.name,
                training_floor=floor, training=train, check=check,
                tail_alpha=alpha, paired_check=limits)
