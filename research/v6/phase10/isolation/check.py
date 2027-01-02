"""Conditional start guarantees, resource limits and a prospective measurement gate."""
import argparse
import json
from math import ceil, isfinite, log
from pathlib import Path

import numpy as np
from scipy.optimize import linprog
from scipy.stats import binom

from benchmarks.__main__ import compare
from simulator.v6.design import LIMIT_KG, LIMIT_KW, LIMIT_KWH
from simulator.v6.phase7.stress import bounds
from simulator.v6.phase8.emergency import E, provision
from ..audit.polytope import OUTAGES, distributions
from ..dependence.model import CELLS, D, LAM, MODES, STATES, T, service, system
from ..dependence.report import groups
from ..verify_evidence import N, TARGET, read, require

HERE = Path(__file__).resolve().parent
RESULTS = HERE/"results.json"
# Primary only, backup only and both. Nominal has no backup outages.
STRATA = sum(1 if p == 0 else 3 for p in OUTAGES.values())
TAIL = .025/(2*STRATA)


def failure_range(t):
    """Exact equal marginals, conditional on controller survival and outage state."""
    require(0 <= t <= 1, "invalid availability")
    return {"minimum": 1-t, "independent": 1-t*t, "maximum": min(1., 2*(1-t))}


def lower_service(x, t, *, shock=0.):
    """Per-state floor t before an optional extra loss of both paths."""
    require(0 <= shock <= 1, "invalid extra common loss")
    require(0 <= t <= 1, "invalid start floor")
    require(x["mixed"] >= x["one"], "mixed service must be at least as good as one")
    # With one regular server, the worst case is coincident start failures.
    # With none, disjoint failures minimize the probability of two usable modules.
    # The extra shock can strike useful starts first, once per pair.
    one_or_more = max(0., t-shock)
    both = max(0., 2*t-1-shock)
    return (x["two"], one_or_more*x["mixed"]+(1-one_or_more)*x["one"],
            both*x["island"])


def minimum(p, x, t, *, shock=0.):
    up = lower_service(x, t, shock=shock)
    down = (x["two"], x["one"], 0.)
    prices = []
    for a, b, h in STATES:
        loss = (1-LAM)*D+LAM*h
        prices.append((1-loss)*up[a+b]+loss*down[a+b])
    return min(sum(float(m)*v for m, v in zip(pi, prices, strict=True))
               for pi in distributions(p, D))


def required_floor(p, x):
    if minimum(p, x, 1.) < TARGET:
        return None
    if minimum(p, x, 0.) >= TARGET:
        return 0.
    lo, hi = 0., 1.
    for _ in range(50):
        mid = (lo+hi)/2
        if minimum(p, x, mid) >= TARGET:
            hi = mid
        else:
            lo = mid
    return hi


def quality_check(p, cells):
    """Keep the original mean start count, impose it per live outage state too.

    Free the assignment of the two yield groups to outages and module outcomes.
    The count representation assumes symmetric labels for singleton starts.
    """
    eq, rhs, ub, _ = system(p, "unrestricted")
    A, B, H, _, K = np.array(CELLS).T
    extra = [np.r_[np.zeros(8), ((A == a) & (B == b) & (H == 0))*(K-2*T)]
             for a, b, h in STATES if h == 0]
    cost = [cells[g][service(a, b, k)]["lower"] if service(a, b, k) else 0.
            for a, b, h, g, k in CELLS]
    fit = linprog(np.r_[np.zeros(8), cost], A_eq=np.vstack([eq, extra]),
                  b_eq=np.r_[rhs, np.zeros(len(extra))], A_ub=ub, b_ub=[.02, 0.],
                  method="highs")
    require(fit.success, fit.message)
    return fit.fun


def max_failures(n):
    """Largest integer failure count supporting the floor in one preplanned test."""
    require(type(n) is int and n > 0, "invalid trial count")
    lo, hi = -1, n
    while hi-lo > 1:
        mid = (lo+hi)//2
        if binom.cdf(mid, n, 1-T) <= TAIL:
            lo = mid
        else:
            hi = mid
    return None if lo < 0 else lo


def schedule(stagger_hours=0., failed_start_hours=0.):
    """Fixed successful start duration. One path can have a preceding failed attempt."""
    require(all(isfinite(v) and v >= 0 for v in (stagger_hours, failed_start_hours)),
            "invalid duration")
    hours, kw = E["startup_hours"], E["startup_kw"]
    _, base = provision(2)
    finish = stagger_hours+failed_start_hours+hours
    pack_draw = base["max_draw_per_module_kwh"]+failed_start_hours*kw
    # Only startup demand is counted here. A path draws continuously during
    # its failed attempt and subsequent full start, with zero reset delay.
    peak = (2 if stagger_hours < hours else 1)*kw
    return dict(latest_ready_h=finish, startup_peak_kw=peak, max_path_kwh=pack_draw,
                time_ok=finish <= hours, pack_ok=pack_draw <= E["energy_kwh"],
                startup_power_ok=peak <= LIMIT_KW)


def resources():
    _, base = provision(2)
    grams = round(1000*(LIMIT_KG-base["kg"]), 8)
    hours = E["startup_hours"]
    return dict(total_isolation_g=grams, equal_path_ceiling_g=grams/2,
                unallocated_kwh=round(LIMIT_KWH-base["kwh"], 8),
                pack_headroom_kwh=E["energy_kwh"]-base["max_draw_per_module_kwh"],
                parallel=schedule(), sequential=schedule(stagger_hours=hours),
                full_retry=schedule(failed_start_hours=hours),
                measured_hardware=False)


def report():
    data = read("confirmation-results.json")
    quality = json.loads((HERE.parent/"dependence/pilot.json").read_text())
    prior = json.loads((HERE.parents[1]/"phase9/results.json").read_text())
    scenarios = {}
    for label, p in OUTAGES.items():
        cells = data["scenarios"][label]["conditional"]
        x = {m: cells[m]["lower"] for m in MODES}
        # Reserve half of the error budget for prospective physical start tests.
        split = {m: bounds(cells[m]["successes"], N, .025/40)["lower"] for m in MODES}
        strata = groups(prior["scenarios"][label]["conditional"], quality["high_loss"][label])
        scenarios[label] = dict(pair_lower=minimum(p, x, T), minimum_t=required_floor(p, x),
                                split_lower=minimum(p, split, T),
                                pilot_quality_lower=quality_check(p, strata))
    planned = 4000
    allowed = max_failures(planned)
    joint = max(0., 1-2*STRATA*float(binom.sf(allowed, planned, .01)))
    return dict(resources=resources(), any_failure=failure_range(T), scenarios=scenarios,
                prospective_only=dict(path_tests=2*STRATA, tail=TAIL,
                                      zero_failure_n=ceil(log(TAIL)/log(T)),
                                      paired_trials_per_state=planned,
                                      total_paired_trials=STRATA*planned,
                                      max_failures_per_path_state=allowed,
                                      joint_pass_floor_if_t_099=joint))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    if parser.parse_args().check:
        compare(report(), json.loads(RESULTS.read_text()))
        print("PASS  Isolation sensitivity, start timing and proposed measurement thresholds.")
    else:
        print(json.dumps(report(), indent=2, allow_nan=False))
