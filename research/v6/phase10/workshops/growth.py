"""Cooperative line expansion under V6 demand. Deterministic, no mission draws."""
import argparse
import json
from fractions import Fraction
from math import isfinite
from pathlib import Path

from benchmarks.__main__ import compare
from simulator.v6.adaptive import budget
from simulator.v6.design import LIMIT_KW
from ..verify_evidence import require
from .accounting import POLICY, schedule

RESULT = Path(__file__).with_name("growth.json")


def natural_growth(initial, team, periods):
    """Two outputs per line. Each fresh team funds one addition, no carry."""
    require(all(type(x) is int and x > 0 for x in (initial, team, periods)), "invalid growth input")
    counts = [initial]
    for _ in range(periods):
        counts.append(counts[-1]+2*counts[-1]//team)
    return counts


def seed_requirement(rows, team, delay=0, *, kg=None, kwh=None):
    """Initial lines needed to meet every generation boundary.

    Charge each pooled contribution once. A line formed by generation j is
    usable from j + 1 + delay. Initial lines are provisioned separately.
    """
    require(type(team) is int and team > 0, "invalid team size")
    require(type(delay) is int and delay >= 0, "invalid delay")
    costs = (("prior_free_kg", kg), ("prior_free_kwh", kwh))
    require((kg is None) == (kwh is None), "supply both resource costs or neither")
    for _, value in costs:
        require(value is None or (isfinite(value) and value > 0), "invalid line cost")
    needed = []
    additions = []
    for i, row in enumerate(rows):
        prior = rows[max(0, i-delay)]
        cap = prior["prior_slots"]//team
        for key, value in costs:
            if value is not None:
                # Preserve exact thresholds at decimal resource boundaries.
                cap = min(cap, Fraction(str(prior[key]))//Fraction(str(value)))
        additions.append(cap)
        needed.append(row["lanes"]-cap)
    seeds = max(needed)
    return dict(team=team, extra_delay=delay, initial_lines=seeds,
                maximum_cumulative_additions=additions,
                binding_generations=[i+1 for i, n in enumerate(needed) if n == seeds])


def study(binary):
    ledger = schedule(binary)
    rows = ledger["generations"]
    design, _ = budget(POLICY, binary)
    # Illustrative timing only. One 25 kW source, no simultaneous loads.
    gap = design.window-design.hours
    mass = ledger["max_kg_per_added_lane"]
    energy = ledger["max_kwh_per_added_lane"]
    return dict(lanes=[row["lanes"] for row in rows],
                final_founder_gap_h=gap, final_gap_energy_kwh=gap*LIMIT_KW,
                count_only=[seed_requirement(rows, k, lag)
                            for k in (2, 3, 4) for lag in (0, 1)],
                pooled_slot_example=dict(
                    kg_per_line=mass, kwh_per_line=energy,
                    at_limit=seed_requirement(rows, 2, kg=mass, kwh=energy),
                    one_gram_more=seed_requirement(rows, 2, kg=mass+.001, kwh=energy),
                    one_kwh_more=seed_requirement(rows, 2, kg=mass, kwh=energy+1.)))


def report():
    return dict(measured=False, ideal_binary=natural_growth(1, 2, 5),
                four_contributors=natural_growth(2, 4, 5),
                binary=study(True), flexible=study(False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    if parser.parse_args().check:
        compare(report(), json.loads(RESULT.read_text()))
        print("PASS  Cooperative expansion, seed counts and commissioning delay.")
    else:
        print(json.dumps(report(), indent=2, allow_nan=False))
