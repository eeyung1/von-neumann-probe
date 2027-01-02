"""Deterministic infrastructure bounds for the Phase 10 parent schedules."""
import argparse
import json
from math import ceil, isfinite
from pathlib import Path

from benchmarks.__main__ import compare
from simulator.v6.adaptive import TERMINAL, budget
from simulator.v6.design import LIMIT_H, LIMIT_KG, LIMIT_KW, LIMIT_KWH
from simulator.v6.lineage import EXTRA
from simulator.v6.phase8.emergency import provision
from simulator.v6.routing import OWNERS
from ..isolation.check import resources
from ..verify_evidence import require

RESULT = Path(__file__).with_name("results.json")
POLICY, BASE = provision(2)
TARGET = 50


def ancestry(terminals):
    """No parent after the founder gets more than two child builds."""
    require(type(terminals) is int and 1 <= terminals <= 64, "invalid G6 count")
    counts = [terminals]
    for _ in range(5):
        counts.append(ceil(counts[-1]/2))
    return counts[::-1]


def material(net_build_kg, new_lanes, lane_kg, stock_kg, yield_fraction):
    """Separate initial usable stock from raw material extracted during the run."""
    require(all(isfinite(x) and x >= 0 for x in (net_build_kg, lane_kg, stock_kg)),
            "invalid mass")
    require(type(new_lanes) is int and new_lanes >= 0, "invalid lane count")
    require(0 < yield_fraction <= 1, "invalid material recovery")
    demand = net_build_kg+new_lanes*lane_kg
    extracted = max(0., demand-stock_kg)/yield_fraction
    waste = (1-yield_fraction)*extracted
    remaining = max(0., stock_kg-demand)
    return dict(demand_kg=demand, extracted_kg=extracted, waste_kg=waste, unused_kg=remaining)


def terminal_ceiling(build_limit):
    """Optimistic inversion of the ancestry constraint, ignoring scheduling."""
    return max((k for k in range(1, 65) if sum(ancestry(k)) <= build_limit), default=0)


def single_source(d, terminals):
    """Favorable lower bound with the third check bypassed on every build."""
    counts = ancestry(terminals)
    hours = d.hours-EXTRA["hours"]
    energy = d.energy-EXTRA["kwh"]
    need = sum(counts)*energy
    terminal_h = 2*d.window
    return dict(successes=counts, builds=sum(counts), hours_per_build=hours,
                energy_per_build_kwh=energy, build_kwh=need,
                mission_mean_kw=need/LIMIT_H, terminal_window_h=terminal_h,
                terminal_mean_kw=terminals*energy/terminal_h,
                terminal_lanes=counts[-2],
                one_lane_build_limit=int(LIMIT_H//hours),
                one_lane_terminal_ceiling=terminal_ceiling(int(LIMIT_H//hours)),
                single_supply_kwh=LIMIT_KW*LIMIT_H,
                one_supply_build_limit=int(LIMIT_KW*LIMIT_H//energy),
                one_supply_terminal_ceiling=terminal_ceiling(int(LIMIT_KW*LIMIT_H//energy)),
                max_g6_from_one_supply_without_storage=int(LIMIT_KW*terminal_h//energy))


def parent_counts(d):
    """Original owners when nothing fails and no jobs are reassigned."""
    output = []
    for i, children in enumerate(d.slots):
        if i == 0:
            owners = [0]*children
        elif d.topology == "three" and i in (2, 5):
            owners = OWNERS if i == 2 else TERMINAL
        else:
            owners = [j//2 for j in range(children)]
        require(len(owners) == children, "missing owner")
        output.append(len(set(owners)))
    return output


def schedule(binary):
    """All 126 slots, no transfers. Charge full ABC and founder extras once."""
    d, _ = budget(POLICY, binary)
    lanes = parent_counts(d)
    mass = round(d.mass, 8)
    extra_kg = BASE["kg"]+resources()["total_isolation_g"]/1000-mass
    extra_kwh = BASE["kwh"]-d.energy
    rows = []
    prior = 0
    for i, (jobs, active) in enumerate(zip(d.slots, lanes, strict=True)):
        # Before this generation can start, pool only previously released slack.
        new = active-1
        prior_mass = prior*(LIMIT_KG-mass)-extra_kg if prior else 0.
        prior_energy = prior*(LIMIT_KWH-d.energy)-extra_kwh if prior else 0.
        duration = (jobs if i == 0 else 2)*d.window
        rows.append(dict(generation=i+1, builds=jobs, lanes=active,
                         new_lanes_total=new, prior_slots=prior,
                         prior_free_kg=round(prior_mass, 8),
                         prior_free_kwh=round(prior_energy, 8),
                         build_mean_kw=jobs*d.energy/duration))
        prior += jobs
    allocated = round(prior*mass+extra_kg, 8)
    return dict(topology=d.topology, generations=rows, build_slots=prior,
                allocated_kg=allocated,
                one_slot_stock_example=material(allocated, 0, 0., LIMIT_KG, .9),
                allocated_kwh=round(prior*d.energy+extra_kwh, 8),
                fixed_parallel_lanes=max(lanes), new_reusable_lanes=max(lanes)-1,
                new_dedicated_lanes=sum(lanes)-1,
                max_kg_per_added_lane=min(r["prior_free_kg"]/r["new_lanes_total"]
                                          for r in rows[1:]),
                max_kwh_per_added_lane=min(r["prior_free_kwh"]/r["new_lanes_total"]
                                           for r in rows[1:]),
                target_floor=single_source(d, TARGET))


def report():
    return {key: schedule(binary) for key, binary in (("binary", True), ("three", False))}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    if parser.parse_args().check:
        compare(report(), json.loads(RESULT.read_text()))
        print("PASS  Workshop capacity, build reservations and infrastructure limits.")
    else:
        print(json.dumps(report(), indent=2, allow_nan=False))
