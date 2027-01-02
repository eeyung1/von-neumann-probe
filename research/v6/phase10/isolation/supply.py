"""Central power sensitivity using the archived service bounds, without new draws."""
import argparse
import json
from math import isfinite
from pathlib import Path

from benchmarks.__main__ import compare
from simulator.v6.capacity import FOUNDER, Layout
from simulator.v6.design import LIMIT_H, LIMIT_KG, LIMIT_KW, LIMIT_KWH
from simulator.v6.logistics import P4
from simulator.v6.phase7.stress import decision
from simulator.v6.phase8.emergency import E, provision
from ..audit.polytope import MODES, OUTAGES
from ..verify_evidence import TARGET, read, require
from .check import T, minimum, resources

RESULT = Path(__file__).with_name("supply.json")
PAIR = 2
START_H = E["startup_hours"]
START_KW = PAIR*E["startup_kw"]
SERVICE_KW = PAIR*P4["service_kw"]
SERVICE_H = E["clearances"]*2.5  # Phase 8 island_queue, back-to-back jobs
PAIR_KWH = PAIR*provision(PAIR)[1]["max_draw_per_module_kwh"]
AVERAGE = LIMIT_KWH/LIMIT_H


def ledger(buffer_kwh, kwh_per_kg, isolation_g):
    """Fully charged usable capacity, no enclosure, losses or generator mass."""
    require(all(isfinite(x) and x >= 0 for x in (buffer_kwh, isolation_g)), "invalid allocation")
    require(isfinite(kwh_per_kg) and kwh_per_kg > 0, "invalid specific energy")
    cells = PAIR*buffer_kwh/kwh_per_kg
    base = Layout(1, 0).reservation()["kg"]+isolation_g/1000
    total = base+max(PAIR*E["mass_kg"], cells)
    return dict(isolation_total_g=isolation_g, cells_kg=cells,
                optimistic_total_kg=total, over_cap_kg=round(max(0., total-LIMIT_KG), 8),
                cells_additional_total_kg=base+PAIR*E["mass_kg"]+cells)


def dispatch(source_kw, buffer_kwh):
    """Best case with constant delivered power and full buffers per path.

    Loads decrease after startup. Check both cumulative energy constraints.
    Energy delivered in excess of demand may be curtailed.
    """
    require(all(isfinite(x) and x >= 0 for x in (source_kw, buffer_kwh)), "invalid supply")
    storage = PAIR*buffer_kwh
    duration = START_H+SERVICE_H
    start = START_H*(START_KW-source_kw)
    full = PAIR_KWH-duration*source_kw
    required = max(0., start, full)
    return dict(delivered_kw=source_kw, usable_kwh_per_path=buffer_kwh,
                min_pair_storage_kwh=required,
                start_shortfall_kwh=max(0., start-storage),
                full_shortfall_kwh=max(0., required-storage),
                min_constant_kw=max(0., START_KW-storage/START_H, (PAIR_KWH-storage)/duration))


def direct(efficiency):
    """No storage. Charge losses to the 300 kWh allocation on each path."""
    require(0 < efficiency <= 1, "invalid delivery efficiency")
    draw = START_KW/efficiency
    energy = PAIR_KWH/(PAIR*efficiency)
    return dict(efficiency=efficiency, input_start_kw=draw,
                other_load_ceiling_kw=LIMIT_KW-draw, input_kwh_per_path=energy,
                within_power_and_energy=draw <= LIMIT_KW and energy <= E["energy_kwh"])


def sensitivity():
    data = read("confirmation-results.json")["scenarios"]
    rows = {}
    for name, p in OUTAGES.items():
        cells = data[name]["conditional"]
        no_pair, rounded = {}, {}
        for field in ("lower", "rate", "upper"):
            x = {m: cells[m][field] for m in MODES}
            # Deliberately grant perfect individual starts with a live controller
            # whenever one regular station survives. Two starts are impossible.
            no_pair[field] = minimum(p, dict(x, island=0.), 1.)
            rounded[field] = minimum(p, x, T, shock=.0477)
        for item in (no_pair, rounded):
            item["status"] = decision(item["lower"], item["upper"], TARGET)
        rows[name] = dict(optimistic_no_pair=no_pair, powered_extra_shock_0477=rounded)
    return rows


def report():
    budget = resources()["total_isolation_g"]
    return dict(measured=False, slot_kwh=LIMIT_KWH, deadline_h=LIMIT_H,
                build_kwh=FOUNDER.energy, build_h=FOUNDER.hours,
                build_mean_kw=FOUNDER.energy/FOUNDER.hours,
                averaging_over_mission_kw=AVERAGE, pair_start_kwh=START_H*START_KW,
                pair_service_kwh=SERVICE_KW*SERVICE_H, full_pair_kwh=PAIR_KWH,
                literal_mass=ledger(40., .5, 100.), original_isolation_mass=ledger(40., .5, budget),
                average_supply=dispatch(AVERAGE, 40.),
                direct_efficiency_floor=max(START_KW/LIMIT_KW, PAIR_KWH/(PAIR*E["energy_kwh"])),
                direct_examples=[direct(e) for e in (1., .9, .85)],
                scenarios=sensitivity())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    if parser.parse_args().check:
        compare(report(), json.loads(RESULT.read_text()))
        print("PASS  Slot accounting, power delivery and no-pair sensitivity.")
    else:
        print(json.dumps(report(), indent=2, allow_nan=False))
