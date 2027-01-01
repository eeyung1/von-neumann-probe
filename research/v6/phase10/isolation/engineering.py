"""Exploratory component, checkpoint and common-fault limits. No new draws."""
import argparse
import json
from math import isfinite
from pathlib import Path

from benchmarks.__main__ import compare
from simulator.v6.design import LIMIT_KW
from simulator.v6.phase7.stress import decision
from simulator.v6.phase8.emergency import E
from ..audit.polytope import MODES, OUTAGES
from ..dependence.model import T
from ..verify_evidence import TARGET, read, require
from .check import minimum, resources

RESULT = Path(__file__).with_name("engineering.json")
PROPOSAL_G = dict(contactor=12, optical_interface_and_driver=7,
                  wiring_and_connectors=3, mounting_and_insulation=3)


def mass(path_a, path_b):
    for path in (path_a, path_b):
        require(path.keys() == PROPOSAL_G.keys(), "incomplete path ledger")
        require(all(isfinite(g) and g > 0 for g in path.values()), "invalid mass")
    total = sum(path_a.values())+sum(path_b.values())
    margin = resources()["total_isolation_g"]-total
    return dict(total_g=total, margin_g=margin, fits=margin >= 0)


def checkpoint(detect_s, reset_s, restore_s, rollback_s, *, other_kw=0.):
    """Symmetric retries with non-overlapping delays and equal peak loads.

    Treat all lost progress as equivalent seconds of the shortened sequence.
    The alternative power calculation assumes perfectly scalable useful work.
    """
    losses = (detect_s, reset_s, restore_s, rollback_s)
    require(all(isfinite(v) and v >= 0 for v in (*losses, other_kw)), "invalid load or time")
    window = E["startup_hours"]*3600
    lost = sum(losses)
    require(lost < window, "no time for useful startup")
    # Preserve the original useful energy per start in the shorter window.
    required = E["startup_kw"]*window/(window-lost)
    # Bound pack use by charging peak even while detecting and resetting.
    extra = (required-E["startup_kw"])*E["startup_hours"]
    headroom = LIMIT_KW-2*required
    return dict(lost_s=lost, unchanged_ready_s=window+lost, unchanged_on_time=lost == 0,
                ideal_min_per_path_kw=required, concurrent_headroom_kw=headroom,
                other_load_kw=other_kw, peak_ok=other_kw <= headroom,
                extra_per_pack_kwh_at_peak=extra,
                pack_ok=extra <= resources()["pack_headroom_kwh"])


def ceiling(p, x):
    """Largest extra conditional common-shock cap retaining the lower bound."""
    if minimum(p, x, T) < TARGET:
        return None
    if minimum(p, x, T, shock=1.) >= TARGET:
        return 1.
    lo, hi = 0., 1.
    for _ in range(50):
        mid = (lo+hi)/2
        if minimum(p, x, T, shock=mid) >= TARGET:
            lo = mid
        else:
            hi = mid
    return lo


def sensitivity():
    archive = read("confirmation-results.json")["scenarios"]
    rows = {}
    for name, p in OUTAGES.items():
        cells = archive[name]["conditional"]
        vectors = {f: {m: cells[m][f] for m in MODES} for f in ("lower", "rate", "upper")}
        grid = []
        for c in (0., .01, .04, .05, .10):
            v = {f: minimum(p, x, T, shock=c) for f, x in vectors.items()}
            grid.append(dict(shock=c, **v, status=decision(v["lower"], v["upper"], TARGET)))
        rows[name] = dict(conditional_shock_limit=ceiling(p, vectors["lower"]), grid=grid)
    return rows


def report():
    rows = sensitivity()
    floor = min(row["grid"][0]["lower"] for row in rows.values())
    delays = dict(detect_s=5, reset_s=5, restore_s=20, rollback_s=30)
    return dict(measured=False, proposed_per_path_g=PROPOSAL_G,
                allocation=mass(PROPOSAL_G, PROPOSAL_G),
                pack_min_kwh_per_kg_if_internal=E["energy_kwh"]/E["mass_kg"],
                illustrative_retry=delays,
                retry=checkpoint(**delays, other_kw=5.),
                equal_marginal_correlation=[-(1-T)/T, 1.],
                extra_blackout_limits=dict(adversarial=floor-TARGET, independent=1-TARGET/floor),
                conditional_common_loss=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    if parser.parse_args().check:
        compare(report(), json.loads(RESULT.read_text()))
        print("PASS  Proposed mass, checkpoint envelope and common-loss sensitivity.")
    else:
        print(json.dumps(report(), indent=2, allow_nan=False))
