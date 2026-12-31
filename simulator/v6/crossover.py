"""Event sweep for the empirical cost crossover with paired uncertainty."""
from collections import Counter
from dataclasses import replace

import numpy as np

from .design import LIMIT_KG, LIMIT_KWH
from .lineage import P3, PHASE, Policy, Sample, run_policy, sample
from .phase2 import interval

GRID = np.linspace(1., 1.5, 51)


def subset(data, rows):
    """Slice potential draws for event replay. Phase 3 uses no repair stock."""
    gens = [replace(g, **{k: (v[:, rows] if k == "votes" else v[rows])
                          for k, v in vars(g).items() if k != "repair"},
                    repair=()) for g in data.gens]
    return Sample(gens, [a[rows] for a in data.inherit], [a[rows] for a in data.third_error],
                  data.third_open[rows], data.handoff[rows])


def discordant(a, b):
    return Counter(wins=int((a & ~b).sum()), losses=int((~a & b).sum()))


def changes(policy, data, binary, cutoffs, orphan):
    """Re-evaluate only rows crossing a threshold. Equal thresholds change together."""
    rows, cols = np.nonzero(orphan & (cutoffs >= GRID[0]) & (cutoffs < GRID[-1]))
    if not len(rows):
        return []
    unique = np.unique(np.column_stack((rows, cutoffs[rows, cols])), axis=0)
    rows, levels = unique[:, 0].astype(int), unique[:, 1]
    affected = subset(data, rows)
    # Throughout [1,1.5] at most one transfer fits a single carrier.
    # At scale 1 apply the slot-specific eligibility just before and after
    # each threshold. This also handles a later request replacing an earlier one.
    prior = cutoffs[rows] >= levels[:, None]
    after = cutoffs[rows] > levels[:, None]
    a = run_policy(policy, affected, 1, P3["inheritance"], allowed=prior)[0]
    b = run_policy(policy, affected, 1, P3["inheritance"], allowed=after)[0]
    delta = b.astype(int) - a.astype(int)
    return [(float(levels[i]), int(delta[i]), bool(binary[rows[i]]))
            for i in np.flatnonzero(delta)]


def sweep(start, events, n, alpha):
    tallies = start.copy()
    steps = {}
    for threshold, delta, binary in events:
        change = steps.setdefault(threshold, Counter())
        if binary:
            change["losses"] -= delta
        else:
            change["wins"] += delta
    ordered = sorted(steps)
    crossings, grid = [], {}
    i = 0
    for x in GRID:
        while i < len(ordered) and ordered[i] < x:
            key = ordered[i]
            before = tallies["wins"]-tallies["losses"]
            tallies.update(steps[key])
            after = tallies["wins"]-tallies["losses"]
            if np.sign(before) != np.sign(after):
                crossings.append(dict(scale=key, before=before, after=after))
            i += 1
        grid[f"{x:.2f}"] = interval(tallies, n, alpha)
    return dict(changes=len(events), crossings=crossings, grid=grid)


def crossover():
    n, size = P3["crossing_n"], P3["block"]
    d = Policy("carry", "AB").hardware
    slack = d.window-d.hours
    cap = min((LIMIT_KG-d.mass)/PHASE["transfer_kg"],
              (LIMIT_KWH-d.energy)/PHASE["transfer_kwh"])
    base = PHASE["transfer_kwh"]/PHASE["transfer_kw"]
    if not (2*base > slack and cap > GRID[-1]):
        raise ValueError("strict event sweep assumptions no longer hold")
    modes = ("parallel", "strict")
    initial = {k: Counter() for k in modes}
    final = {k: Counter() for k in modes}
    events = {k: [] for k in modes}
    carry = {k: Counter() for k in ("conservative", "above_cap")}
    unstable = 0
    for block, offset in enumerate(range(0, n, size)):
        data = sample(P3["crossing_seed"], block, min(size, n-offset), .9)
        binary = run_policy(Policy("binary", "AB"), data, 1, P3["inheritance"])[0]
        trace = {}
        flex = Policy("carry", "AB")
        free = run_policy(flex, data, 0, P3["inheritance"], trace=trace)[0]
        orphan, spare = trace["orphan"], trace["spare"]
        duration = base+data.handoff
        # Below the cap these rows always admit the same first k transfers
        # unless their total at maximum scale exceeds seven shifts of slack.
        first_k = orphan & (orphan.cumsum(axis=1) <= spare[:, None])
        uncertain = (duration*first_k).sum(axis=1)*cap > 7*slack
        unstable += int(uncertain.sum())
        carry["conservative"].update(discordant(free & ~uncertain, binary))
        blocked = run_policy(flex, data, cap+.001, P3["inheritance"])[0]
        carry["above_cap"].update(discordant(blocked, binary))
        for mode in modes:
            policy = Policy(mode, "AB")
            for x, target in ((1, initial), (1.5, final)):
                a = run_policy(policy, data, x, P3["inheritance"])[0]
                target[mode].update(discordant(a, binary))
            events[mode].extend(changes(policy, data, binary, slack/duration, orphan))
    alpha = P3["alpha"]/(4*(len(GRID)*len(modes)+len(carry)))
    result = {}
    for mode in modes:
        result[mode] = sweep(initial[mode], events[mode], n, alpha)
        end = result[mode]["grid"]["1.50"]
        if any(end[k] != final[mode][k] for k in ("wins", "losses")):
            raise RuntimeError("event sweep disagrees with direct simulation")
    result["carry"] = dict(cap=cap, uncertain=unstable,
                           **{k: interval(v, n, alpha) for k, v in carry.items()})
    return result
