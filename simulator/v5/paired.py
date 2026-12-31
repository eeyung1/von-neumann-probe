"""Reproducible paired development benchmark, with an exact fixed-cost suffix.

Only G2 can change policy decisions. Cache identical G1/G2 event histories,
then remove all descendants of failed positions in G3 through G6. Each reached
suffix slot incurs the full nominal debit, even on a late failure. This
specialization is only valid for the single declared development scenario.
"""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from functools import cache
from hashlib import sha256, shake_256
import json
from pathlib import Path
from struct import Struct
from typing import NamedTuple

from . import anchors, core, estimates, policies
from .challenges import ROOT, STUDY, verify_baseline
from .mission import Case, Failure, Mission, allowed_children

FILE = ROOT / "research/v5/development.json"
CONFIG = json.loads(FILE.read_text())
N = CONFIG["replicates"]
ALPHA = STUDY["analysis"]["primary_family_alpha"] / (9 * CONFIG["population_scenarios"])
if (CONFIG["namespace"] != "v5.0-development" or CONFIG["seed"] == 29
        or CONFIG["generator"] != "shake256-be64-v1" or CONFIG["failure_hour"] != 1080
        or CONFIG["population_scenarios"] != 1 or N != 1_000_000):
    raise ValueError("unsupported development design")
KEY = "/".join(str(CONFIG[k]) for k in ("namespace", "name", "generator", "seed")).encode()
WORDS = Struct(">262Q")  # 126 first attempts, 126 faults, 6 outages, 4 repairs
SCALE = 1 << 64
THRESHOLDS = tuple(tuple(int((1-y)*SCALE) for y in anchors.slot_yields(n))
                   for n in (4, 6, 7))
MAX_FAIL = tuple(map(max, zip(*THRESHOLDS)))
FAULT = int(CONFIG["false_release_per_released_slot"] * SCALE)
OUTAGE = int(CONFIG["outage_per_generation"] * SCALE)
RECOVER = int(CONFIG["recovery_functional_probability"] * SCALE)
PROFILE = {p: (4, 6, 7).index(n) for p, n in anchors.POLICY_PROTECTED_SLOTS.items()}


def draw_words(index):
    """Fixed offsets encode cause, attempt and slot, which determines generation."""
    raw = shake_256(KEY + b"/" + index.to_bytes(8, "big")).digest(WORDS.size)
    return WORDS.unpack(raw)


def draw(index):
    return classify(draw_words(index))


def classify(numbers):
    """Apply the baseline thresholds to a fixed indexed draw."""
    outage = next((i+1 for i, v in enumerate(numbers[252:258]) if v < OUTAGE), 7)
    length = (1 << min(outage, 7)) - 2
    potential = [(i, v) for i, v in enumerate(numbers[:length]) if v < MAX_FAIL[i]]
    failures = tuple(tuple(i+1 for i, v in potential if v < cut[i]) for cut in THRESHOLDS)
    defects = tuple(i+1 for i, v in enumerate(numbers[126:126+length]) if v < FAULT)
    repair = sum(1 << i for i, value in enumerate(numbers[258:], 3)
                 if value < RECOVER and any(i in group for group in failures))
    return failures, defects, outage, repair


def case_for(pattern, policy, index=0):
    failures, defects, outage, repair = pattern
    failed = failures[PROFILE[policy]]
    # The first visible G2 failure is ordered by shift, then by node ID.
    first = next((s for s in (3, 5, 4, 6) if s in failed and core.parent_slot(s) not in failed), 0)
    return Case(name=CONFIG["name"], run=index, failures={i: Failure() for i in failed},
                outage=outage, defects=defects, false_accepts=defects,
                recovery_ok=bool(repair & (1 << first)), kit_slots=tuple(CONFIG["g2_kit_slots"]))


def mask(slots):
    return sum(1 << s for s in slots)


def descendants(slot, restricted=None):
    return sum((1 << c) | descendants(c, restricted)
               for c in allowed_children(slot, restricted))


BELOW = {s: descendants(s) for s in range(7, 127)}
TERMINALS = mask(range(63, 127))
FIRST = mask(range(7, 127, 2))
BEFORE = {g: mask(range(7, (1 << g)-1)) for g in range(1, 8)}
BUDGET = {h: core.hardware_budget(h) for h in "ABC"}


@cache
def prefix(policy, hardware, failures, faults, outage, repair):
    pattern = ((failures,) * 3, faults, outage, repair)
    mission = Mission(policy, hardware, case_for(pattern, policy), trace=False)
    r = mission.run(depth=2)
    live = sum(descendants(s, mission.restricted) for s in r["released"] if s >= 3)
    reasons = tuple(sorted({reason for _, _, _, items in r["refusals"] for reason in items}))
    return live, r, reasons


class Outcome(NamedTuple):
    K: int
    B: bool
    outage: bool
    eligible: bool
    detected: bool
    attempted: bool
    completed: bool
    capacity: int
    mass_kg: float
    energy_kwh: float
    elapsed_h: int
    peak_kw: float
    reasons: tuple

    @property
    def J(self):
        return self.K >= 50 and not self.B


def evaluate(pattern, policy, hardware):
    failures, defects, outage, repair = pattern
    failed = failures[PROFILE[policy]]
    early = tuple(s for s in failed if s < 7)
    early_faults = tuple(s for s in defects if s < 7)
    live, r, reasons = prefix(policy, hardware, early, early_faults, min(outage, 3),
                              repair & mask(early))
    # Prefix outage 3 and survival both process two complete generations.
    reached = live & BEFORE[outage]
    for s in failed:
        if s >= 7:
            reached &= ~BELOW[s]
    released = reached & ~mask(failed)
    bad = mask(defects) & released
    count = (released & ~bad & TERMINALS).bit_count()
    elapsed = int(r["elapsed_h"])
    if reached:
        generation = reached.bit_length().bit_length() - 1
        last = reached & ~BEFORE[generation]
        final_shift = (last & ~FIRST) or last
        elapsed = (generation * 2 - int(not (last & ~FIRST))) * 1200
        if not final_shift & released:
            elapsed -= 120
    if outage <= 6 and live & ~BEFORE[outage]:
        # Aborting at the next generation boundary requires a surviving parent.
        survivors = live
        for s in failed:
            if s >= 7:
                survivors &= ~BELOW[s]
        if survivors & ~BEFORE[outage]:
            elapsed = (outage - 1) * 2400
    b = BUDGET[hardware]
    attempts = reached.bit_count()
    mass = r["mass_kg"] + attempts * b["build_mass_kg"]
    energy = r["energy_kwh"] + attempts * b["build_energy_kwh"]
    return Outcome(count, bool(r["B"] or bad), outage <= 6, r["eligible"], r["detected"],
                   r["attempted"], r["completed"], r["capacity"], float(mass),
                   float(energy), elapsed, float(r["peak_kw"]), reasons)


def cell_summary(hist, policy, hardware):
    n = sum(hist.values())

    def number(fn):
        return sum(w for x, w in hist.items() if fn(x))

    def resource(key):
        values = Counter()
        for x, w in hist.items():
            values[getattr(x, key)] += w
        return estimates.resource(values)

    failures = Counter()
    refusals = Counter()
    for x, w in hist.items():
        label = [s for s, flag in (("count", x.K < 50), ("defect", x.B),
                                   ("outage", x.outage)) if flag]
        failures["+".join(label) or "none"] += w
        for reason in x.reasons:
            refusals[reason] += w
    survivors = number(lambda x: not x.outage)
    eligible = number(lambda x: x.eligible)
    restored = number(lambda x: x.eligible and x.capacity)
    successes = number(lambda x: x.J)
    return dict(hardware=hardware, policy=policy, scenario=CONFIG["name"], trials=n,
                successes=successes, J=successes/n, lower_J=estimates.lower(successes, n, ALPHA),
                surviving=survivors, J_given_survival=successes/survivors if survivors else None,
                count_short=number(lambda x: x.K < 50), defective=number(lambda x: x.B),
                hard_violations=0, overlaps=dict(sorted(failures.items())),
                eligible=eligible, detected_eligible=number(lambda x: x.eligible and x.detected),
                attempted_eligible=number(lambda x: x.eligible and x.attempted),
                completed_eligible=number(lambda x: x.eligible and x.completed),
                restored_eligible=restored, eta=restored/eligible if eligible else None,
                attempted=number(lambda x: x.attempted),
                infeasible_candidates_by_mission=dict(sorted(refusals.items())),
                mass_kg=resource("mass_kg"), energy_kwh=resource("energy_kwh"),
                elapsed_h=resource("elapsed_h"), peak_kw=resource("peak_kw"))


def group(bounds):
    return Counter(draw(i) for i in range(*bounds))


def patterns(n, workers, resume=None):
    """Save individual completed index blocks as JSON, never evaluation draws."""
    batches = [(i, min(n, i+25000)) for i in range(0, n, 25000)]
    combined = Counter()
    todo = []
    version = sha256(FILE.read_bytes() + Path(__file__).read_bytes()
                     + Path(anchors.__file__).read_bytes()).hexdigest()

    def path(span):
        return resume / f"{version}-{span[0]}-{span[1]}.json"

    def collect(span, counts):
        if sum(counts.values()) != span[1]-span[0]:
            raise ValueError("incomplete replicate block")
        combined.update(counts)

    for span in batches:
        if resume and path(span).exists():
            counts = Counter()
            for (profiles, bad, outage, repair), count in json.loads(path(span).read_text()):
                counts[(tuple(map(tuple, profiles)), tuple(bad), outage, repair)] += count
            collect(span, counts)
        else:
            todo.append(span)
    if todo:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            for span, counts in zip(todo, pool.map(group, todo)):
                collect(span, counts)
                if resume:
                    resume.mkdir(parents=True, exist_ok=True)
                    temp = path(span).with_suffix(".tmp")
                    temp.write_text(json.dumps(list(counts.items())))
                    temp.replace(path(span))
    return combined


def benchmark(n=N, workers=1, resume=None):
    if not 0 < n <= N:
        raise ValueError("invalid sample size")
    verify_baseline()
    # The compressed suffix has no repair or concurrent loads. Prove its
    # one-attempt envelope before aggregating, abort on any violation.
    for b in BUDGET.values():
        if (b["build_mass_kg"] > core.SLOT_MASS_KG
                or b["build_energy_kwh"] > core.SLOT_ENERGY_KWH
                or b["build_energy_kwh"] / core.NOMINAL_BUILD_HOURS > core.SHARED_SUPPLY_KW
                or core.NOMINAL_BUILD_HOURS > core.WINDOW_HOURS):
            raise ValueError("inadmissible suffix budget")
    patterns_by_count = patterns(n, workers, resume)
    if sum(patterns_by_count.values()) != n:
        raise ValueError("incomplete mission sample")
    rows, pairs = [], []
    comparison = STUDY["comparison"]
    contrasts = [comparison["primary"], *comparison["secondary"]]
    for hardware in "ABC":
        cells = {p: Counter() for p in policies.POLICY_IDS}
        discordant = Counter()
        for pattern, weight in patterns_by_count.items():
            outcomes = {}
            for policy, hist in cells.items():
                x = evaluate(pattern, policy, hardware)
                hist[x] += weight
                outcomes[policy] = x.J
            for a, b in contrasts:
                if outcomes[a] != outcomes[b]:
                    discordant[a, b, outcomes[a]] += weight
        rows.extend(cell_summary(h, p, hardware) for p, h in cells.items())
        for a, b in contrasts:
            paired = estimates.paired(discordant[a, b, True], discordant[a, b, False], n, ALPHA)
            totals = {r["policy"]: r["successes"] for r in rows if r["hardware"] == hardware}
            if paired["wins"] - paired["losses"] != totals[a] - totals[b]:
                raise ValueError("paired outcomes failed to reconcile")
            pairs.append(dict(hardware=hardware, contrast=f"{a}-{b}",
                              primary=[a, b] == comparison["primary"], **paired))
    return dict(synthetic=True, complete=n == N, decision="unresolved",
                input_sha256=sha256(FILE.read_bytes()).hexdigest(),
                scenario=CONFIG, tail_alpha=ALPHA, cells=rows, contrasts=pairs,
                nondominated=estimates.frontier(rows),
                common_reservations=dict(slots=126, mass_kg=12600, energy_kwh=2520000,
                                         assigned_external_kg=1.26, internal_kit_kg=0.02),
                limits=dict(slot_kg=100, slot_kwh=20000, workshop_kw=25, mission_h=14400))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trials", type=int, default=N)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--resume", type=Path)
    args = parser.parse_args()
    print(json.dumps(benchmark(args.trials, args.workers, args.resume), indent=2))
