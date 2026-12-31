"""Exploratory P6 versus P2 under a fixed budget of planned prevention effort."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from math import exp, isclose

from . import anchors, estimates, exact, paired

FILE = exact.BASE / "reserve-cost.json"
PLAN = json.loads(FILE.read_text())
SOURCES = {key: tuple(v) for key, v in PLAN["source_slots"].items()}
GRID = [("G1", 0)] + [(s, c) for s, amounts in PLAN["total_debits"].items() for c in amounts]
BASE = anchors.policy_yields("P2")
BUDGET = anchors.reserved_effort(BASE)
PER_SLOT = anchors.slot_effort(BASE[0])
CONTROL = exact.terms("P2").probability(BASE[:6])
ALPHA = exact.STUDY["analysis"]["primary_family_alpha"] / (9 * len(GRID))


def adjusted(source, debit):
    """Displace prevention on every mission, including those with no failure."""
    slots = SOURCES[source]
    if not 0 <= debit <= PER_SLOT * len(slots):
        raise ValueError("debit exceeds available prevention effort")
    remaining = PER_SLOT - debit / len(slots)
    changed = 1 - (1 - anchors.BASELINE_YIELD) * exp(-anchors.BETA * remaining)
    return tuple(changed if i in slots else y for i, y in enumerate(BASE[:6], 1))


def advantage(source, debit, recovery=exact.LAW["recovery_functional_probability"]):
    model = exact.terms("P6", recovery=recovery)
    return model.probability(adjusted(source, debit)) - CONTROL


def threshold(source, recovery=exact.LAW["recovery_functional_probability"]):
    """Find the first tie with P2, keeping all later yields fixed."""
    lo, hi = 0., PER_SLOT * len(SOURCES[source])
    model = exact.terms("P6", recovery=recovery)
    # With G2 yield y, J is proportional to a*y^4 + b*(1-y)*y^3.
    # Its derivative has sign 4*a*y + b*(3-4*y), positive if b < 4*a.
    if sum(model.rescue) >= 4 * model.intact:
        raise ValueError("monotonicity has not been established")
    if advantage(source, lo, recovery) <= 0:
        return 0.
    if advantage(source, hi, recovery) > 0:
        return None
    for _ in range(60):
        mid = (lo + hi)/2
        if advantage(source, mid, recovery) > 0:
            lo = mid
        else:
            hi = mid
    return (lo + hi)/2


CUTS = tuple(tuple(int((1-y)*paired.SCALE) for y in adjusted(s, c)) for s, c in GRID)
MAXIMUM = tuple(map(max, zip(*CUTS)))


def group(span):
    """Compress equal outcomes while retaining the original repair words.

    A displaced build can fail even when it succeeded on every original
    profile. Its previously unused repair draw must remain available.
    """
    counts = Counter()
    for index in range(*span):
        words = paired.draw_words(index)
        profiles, defects, outage, _ = paired.classify(words)
        failures = profiles[2]
        changed = tuple((i, value) for i, value in enumerate(words[:6])
                        if value < MAXIMUM[i] and i+1 not in failures
                        and (1 if i < 2 else 2) < outage)
        additions = ()
        if changed:
            additions = tuple(tuple(i+1 for i, v in changed if v < cut[i])
                              for cut in CUTS)
        repair = sum(1 << i for i, v in enumerate(words[258:], 3)
                     if v < paired.RECOVER and (i in failures or words[i-1] < MAXIMUM[i-1]))
        counts[failures, defects, outage, repair, additions] += 1
    return counts


def matrix(n, workers):
    if not 1 <= n <= paired.N or workers < 1:
        raise ValueError("bad sample size or worker count")
    counts = Counter()
    spans = [(i, min(n, i+25000)) for i in range(0, n, 25000)]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for part in pool.map(group, spans):
            counts.update(part)
    if sum(counts.values()) != n:
        raise ValueError("incomplete paired sample")
    return counts


def outcomes(counts, hardware):
    """Reuse unchanged histories across debits and group paired outcomes."""
    histograms = [Counter() for _ in GRID]
    for (failed, defects, outage, repair, additions), weight in counts.items():
        def run(slots, policy):
            return paired.evaluate(((slots,)*3, defects, outage, repair), policy, hardware)

        p2 = run(failed, "P2")
        seen = {(): run(failed, "P6")}
        for i, hist in enumerate(histograms):
            extra = additions[i] if additions else ()
            if extra not in seen:
                seen[extra] = run(tuple(sorted(failed + extra)), "P6")
            hist[p2, seen[extra]] += weight
    return histograms


def summarize(hist, hardware, source, debit, n):
    wins = losses = 0
    p2, p6 = Counter(), Counter()
    for (a, b), w in hist.items():
        p2[a] += w
        p6[b] += w
        wins += w * (b.J and not a.J)
        losses += w * (a.J and not b.J)
    left = paired.cell_summary(p2, "P2", hardware)
    right = paired.cell_summary(p6, "P6", hardware)
    if left["trials"] != n or right["trials"] != n or (
            right["successes"] - left["successes"] != wins - losses):
        raise ValueError("pairing failed")
    delta = estimates.paired(wins, losses, n, ALPHA)
    values = adjusted(source, debit)
    prevention = anchors.reserved_effort(values + BASE[6:])
    if not isclose(prevention + debit, BUDGET, abs_tol=1e-10, rel_tol=0):
        raise ValueError("planned effort failed to reconcile")
    return dict(source=source if debit else "none", debit=debit, hardware=hardware,
                prevention_effort=prevention, g1_yield=values[0], g2_yield=values[2],
                exact_difference=advantage(source, debit), p2_successes=left["successes"],
                p6_successes=right["successes"], p6_J=right["J"],
                p6_lower_J=estimates.lower(right["successes"], n, ALPHA),
                p6_eligible=right["eligible"], p6_attempted=right["attempted"],
                p6_restored_eligible=right["restored_eligible"],
                p6_mean_mass_kg=right["mass_kg"]["mean"],
                p6_mean_energy_kwh=right["energy_kwh"]["mean"], **delta)


def report(n=paired.N, workers=1):
    paired.verify_baseline()
    if PLAN["base"] != paired.CONFIG["name"] or BASE != anchors.policy_yields("P6"):
        raise ValueError("incompatible comparison")
    counts = matrix(n, workers)
    rows = []
    for hw in "ABC":
        for (source, cost), hist in zip(GRID, outcomes(counts, hw), strict=True):
            rows.append(summarize(hist, hw, source, cost, n))
    return dict(study=PLAN["study"], synthetic=True, decision="unresolved",
                input_sha256=sha256(FILE.read_bytes()).hexdigest(),
                base_sha256=sha256(paired.FILE.read_bytes()).hexdigest(),
                trials=n, complete=n == paired.N, comparison_tail=ALPHA,
                reserved_effort=BUDGET, exact_p2=CONTROL,
                break_even={s: threshold(s) for s in SOURCES}, comparisons=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--trials", type=int, default=paired.N)
    args = parser.parse_args()
    print(json.dumps(report(args.trials, args.workers), indent=2))
