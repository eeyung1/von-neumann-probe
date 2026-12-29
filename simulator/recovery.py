"""Capacity and synthetic decision checks. No device or network interfaces."""
from decimal import Decimal as D
from math import comb, fsum
from random import Random
from collections import Counter
from itertools import accumulate
from bisect import bisect_left

# Stage energy (kWh) and nominal duration (hours).
STAGES = ((2, 1), (8, 2), (15, 4), (160, 6), (30, 3))
MASSES = {"A": "99.98", "B": "95.00", "C": "97.50"}
STRATA = ("independent_split", "shared_burst_split", "split_depot_offline",
          "burst_depot_offline")


def budget(mass, cap_kw=25):
    cap = D(str(cap_kw))
    mass = D(str(mass))
    if cap <= 0 or not 0 < mass <= D("99.98"):
        raise ValueError("Positive power and mass within the cut model required")
    cycle_hours = sum(max(D(h), D(e) / cap) for e, h in STAGES)
    cycle_kwh = sum(e for e, h in STAGES)
    available = D("1627.78") - (D("99.98") - mass) * 188
    if available < 0:
        raise ValueError("Build would exceed the energy budget")
    cycles = int(min(available // cycle_kwh, D(120) // cycle_hours))
    return dict(mass_kg=float(mass), margin_kg=float(100 - mass),
                available_kwh=float(available), cycle_hours=float(cycle_hours),
                cycle_kwh=cycle_kwh, cycles=cycles,
                remaining_hours=float(120 - cycles * cycle_hours),
                remaining_kwh=float(available - cycles * cycle_kwh))


def decide(a, b, reference, verified, hours, kwh):
    """Toy single-bit images. The independent reference can be unavailable.

    A candidate needs a matching trusted reference and complete verification.
    A split alone never decides which bank to use.
    """
    candidates = {int(x.bit_count() >= 3) for x in (a, b)}
    if reference is None or reference not in candidates or not verified:
        return "quarantine"
    limit = budget(MASSES["C"])
    if not (0 <= hours <= 120 and 0 <= kwh <= limit["available_kwh"]):
        return "quarantine"
    return "verified_candidate"


def stress(cases, p, seed):
    """Deterministic test fixture mix. Reference is zero, faulty copies read one."""
    rng = Random(seed)
    splits = [(a, b) for a in range(32) for b in range(32)
              if (a.bit_count() >= 3) != (b.bit_count() >= 3)]
    counts = [a.bit_count() + b.bit_count() for a, b in splits]
    cdf = list(accumulate(p**k * (1 - p)**(10 - k) for k in counts))
    results = {}
    for name in STRATA:
        outcomes = Counter()
        for _ in range(cases[name]):
            if "burst" in name:
                # Two shared bad positions plus a third on one side.
                x, y, z = rng.sample(range(5), 3)
                a = b = (1 << x) | (1 << y)
                a |= 1 << z
                if rng.randrange(2):
                    a, b = b, a
            else:
                a, b = splits[bisect_left(cdf, rng.random() * cdf[-1])]
            offline = "offline" in name
            delay = rng.randint(1, 6) if offline else 0
            # Check the hold while offline. Then exercise both verification outcomes.
            if offline:
                outcomes[decide(a, b, None, True, 0, 0)] += 1
            for verified in (True, False):
                outcomes[decide(a, b, 0, verified, 16.4 + delay, 215)] += 1
        results[name] = dict(injections=cases[name], **outcomes)
    return results


def split_tail(successes, threshold=.0309):
    """Upper tail under a binomial null, 1000 independent representative splits."""
    return fsum(comb(1000, k) * threshold**k * (1 - threshold)**(1000 - k)
                for k in range(successes, 1001))
