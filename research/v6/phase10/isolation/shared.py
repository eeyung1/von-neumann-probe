"""Shared power and modular supply sensitivity, based on archived counts only."""
import argparse
import json
from math import ceil, isfinite
from pathlib import Path

from scipy.stats import binom

from benchmarks.__main__ import compare
from simulator.v6.design import LIMIT_KW
from ..audit.polytope import MODES, OUTAGES
from ..verify_evidence import TARGET, read, require
from .check import T, minimum, resources
from .supply import AVERAGE, SERVICE_KW, START_H, START_KW, dispatch, ledger

RESULT = Path(__file__).with_name("shared.json")
ETA = .9


def delivery():
    output = LIMIT_KW*ETA
    spare = output-START_KW
    prior = dispatch(AVERAGE, 40.)["start_shortfall_kwh"]
    left = max(0., prior-START_H*spare)
    return dict(net_kw=output, spare_kw=spare, spare_kwh_in_start=START_H*spare,
                old_gap_kwh=prior, idle_time_h=prior/output,
                hypothetical_recharge_h=min(START_H, prior/spare)+left/(output-SERVICE_KW),
                new_start_gap_kwh=dispatch(output, 0.)["start_shortfall_kwh"])


def blackout(floor, probability, *, independent):
    """Loss of ALL clearance causes mission failure. Return a lower bound."""
    require(0 <= floor <= 1 and 0 <= probability <= 1, "invalid probability")
    return floor*(1-probability) if independent else max(0., floor-probability)


def boundary(floor):
    if floor < TARGET:
        return None
    return dict(arbitrary=floor-TARGET, independent=1-TARGET/floor)


def joint():
    data = read("confirmation-results.json")["scenarios"]
    rates = {name: {m: row["conditional"][m]["lower"] for m in MODES}
             for name, row in data.items()}
    rows = []
    for c in (0., .01, .04, .0477):
        lower = {name: minimum(p, rates[name], T, shock=c) for name, p in OUTAGES.items()}
        floor = min(lower.values())
        rows.append(dict(emergency_only_cap=c, lower=lower,
                         additional_all_clearance_limits=boundary(floor)))
    return rows


def modular(unit_kw, count, outage):
    """Illustrative independent unit availability over the full operating window."""
    require(isfinite(unit_kw) and unit_kw > 0 and type(count) is int and count > 0,
            "invalid generation bank")
    require(0 <= outage <= 1, "invalid unavailability")
    needed = ceil(START_KW/(ETA*unit_kw))
    insufficient = float(binom.sf(count-needed, count, outage))
    delivered = min(LIMIT_KW, count*unit_kw)*ETA
    return dict(unit_kw=unit_kw, installed=count, required_online=needed,
                outage=outage, insufficient=insufficient,
                storage_if_all_online_kwh=dispatch(delivered, 0.)["min_pair_storage_kwh"])


def report():
    rows = joint()
    base = min(rows[0]["lower"].values())
    banks = []
    for kw in (1, 2):
        needed = ceil(START_KW/(ETA*kw))
        for n in range(needed, needed+5):
            bank = modular(kw, n, .01)
            bank["conservative_floor"] = blackout(base, bank["insufficient"], independent=False)
            banks.append(bank)
    storage = []
    for b in (0., 5., 10., 20.):
        kw = dispatch(0., b)["min_constant_kw"]/ETA
        storage.append(dict(kwh_per_path=b, min_source_kw=kw, min_2kw_units=ceil(kw/2),
                            **ledger(b, .5, resources()["total_isolation_g"])))
    return dict(measured=False, efficiency=ETA, delivery=delivery(),
                storage=storage, two_2kw_units=modular(2, 2, 0.),
                joint_limits=rows,
                all_clearance_loss_0477=dict(
                    arbitrary=blackout(base, .0477, independent=False),
                    independent=blackout(base, .0477, independent=True)),
                modular_examples=banks)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    if parser.parse_args().check:
        compare(report(), json.loads(RESULT.read_text()))
        print("PASS  Shared supply, storage and combined outage limits.")
    else:
        print(json.dumps(report(), indent=2, allow_nan=False))
