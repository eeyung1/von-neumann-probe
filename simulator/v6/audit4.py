"""Separate analytical and scalar checks for the phase 4 synthetic model."""
from fractions import Fraction as F
from itertools import product
from math import exp, floor, pi, sqrt

import numpy as np
from scipy.integrate import quad
from scipy.special import ndtr, ndtri
from scipy.stats import binomtest

from .lineage import PHASE, PLAN, Policy, sample
from .logistics import P4, Case, couple, downstream, transport
from .mission import gates


def defective_acceptance(q):
    """Integrate over A and B and sum over all elementary five-vote outcomes."""
    error = PLAN["vote_error"]
    e = sum(error**sum(v)*(1-error)**(5-sum(v))
            for v in product((0, 1), repeat=5) if sum(v) >= 3)
    marginal = PLAN["permissive_reference"]
    threshold = ndtri(marginal)
    r = PLAN["shared_correlation"][3][4]

    def integrand(x):
        return exp(-x*x/2)/sqrt(2*pi)*ndtr((threshold-r*x)/sqrt(1-r*r))

    both = quad(integrand, -np.inf, threshold, epsabs=1e-13, epsrel=1e-12)[0]
    weights = (1-2*marginal+both, marginal-both, marginal-both, both)
    probability = 0.
    for weight, (a, b) in zip(weights, product((e, 1.), repeat=2)):
        c = q*(a+b)/2 + (1-q)*(marginal+(1-marginal)*e)
        probability += weight*a*b*c
    return float(probability)


def inspection_audit():
    n = P4["audit_n"]
    observed = dict.fromkeys(P4["copy_probability"], 0)
    for block, start in enumerate(range(0, n, P4["block"])):
        size = min(P4["block"], n-start)
        data = sample(P4["audit_seed"], block, size, P4["rho"])
        u = np.random.default_rng([P4["audit_seed"], block, 3]).random(size)
        g = data.gens[0]
        accepted = gates(g, 5, True, defect=np.ones_like(g.defect))[:, 0]
        for q in observed:
            c = couple(data, q, u)
            observed[q] += int((accepted & (c.third_open[:, 0] | c.third_error[0][:, 0])).sum())
    report = {}
    for q, count in observed.items():
        probability = defective_acceptance(q)
        if binomtest(count, n, probability).pvalue < 1e-6:
            raise RuntimeError("single-candidate inspection disagrees with quadrature")
        report[str(q)] = dict(exact=probability, observed=count, trials=n)
    return report


def scalar_queue(d, case, mask, handoff):
    """Rational, absolute-hour simulation independent of vector queue updates."""
    window = F(14400, 13)
    duration = F(str(d.hours))
    scale = F(str(case.scale))
    flight = scale*F(PHASE["transfer_kwh"], PHASE["transfer_kw"])
    back = flight*F(str(case.back))
    owners = PHASE["g3_owners"]
    result = [parent if mask[parent] else -1 for parent in owners]
    spare = [i for i in range(6) if mask[i] and owners.count(i) == 1]
    energy = F(str(d.energy))+scale*PHASE["transfer_kwh"]+back*P4["return_kw"]
    mass = F(str(d.mass))+scale*F(str(PHASE["transfer_kg"]))
    clock = 6*window
    lag = [F(0)]*8
    if mass <= 100 and energy <= 20000:
        for j, parent in enumerate(result):
            if parent >= 0 or not spare:
                continue
            arrival = clock + flight + scale*handoff
            if arrival+7*duration <= 14400:
                result[j] = spare.pop(0)
                lag[j] = max(F(0), arrival+duration-7*window)
                clock = arrival+back
    return result, lag


def queue_audit():
    masks = list(product((False, True), repeat=6))
    checked = 0
    for bank, price, fraction, delay in product(("AB", "ABC"), P4["transfer_scale"],
                                                P4["return_fraction"], (0, PHASE["handoff_max_h"])):
        d = Policy("carry", bank).hardware
        case = Case(0, price, fraction, 0)
        owners, active, lag, _ = transport(d, case, np.asarray(masks), np.zeros(64, bool),
                                            np.full((64, 8), delay))
        for i, mask in enumerate(masks):
            ids, waits = scalar_queue(d, case, mask, delay)
            if (np.where(active[i], owners[i], -1).tolist() != ids or
                    not np.allclose(lag[i], list(map(float, waits)), rtol=0, atol=1e-9)):
                raise RuntimeError("carrier differs from rational schedule")
            checked += 1
    return checked


def station_audit():
    checked = 0
    for bank, topology, g, service in product(("AB", "ABC"), ("binary", "carry"),
                                              (3, 4, 5), P4["service_hours"]):
        d = Policy(topology, bank).hardware
        width = d.slots[g-1]
        parents = [i for i in range(width) for j in (0, 1)
                   if not (d.topology == "three" and g == 5 and j and i in (7, 15, 23))]
        rows = np.arange(64)[:, None]
        cols = np.arange(width)
        live = ((rows >> (cols % 6)) & 1).astype(bool)
        lag = ((rows + cols*7) % 11)*9.
        active, delay, missed, _ = downstream(d, g, np.array(parents), live, lag, service)
        opening = 14400 - (6-g)*2*d.window
        for row in range(64):
            clock = opening
            finish = {}
            for j in sorted(np.flatnonzero(live[row]), key=lambda j: (lag[row, j], j)):
                clock = max(clock, opening+lag[row, j])+service
                first = clock+d.hours
                finish[j] = [first, max(first, opening+d.window)+d.hours]
            cancellations = 0
            for k, parent in enumerate(parents):
                if parent not in finish:
                    if active[row, k]:
                        raise RuntimeError("orphaned build")
                    continue
                end = finish[parent].pop(0)
                cancellations += int(end > 14400+1e-9)
                expected = max(0, end-opening-2*d.window)
                if active[row, k] != (end <= 14400+1e-9) or abs(expected-delay[row, k]) > 1e-8:
                    raise RuntimeError("downstream time mismatch")
            if cancellations != missed[row]:
                raise RuntimeError("downstream cancellations mismatch")
            checked += 1
    return checked


def audit():
    service = max(P4["service_hours"])
    bounds = {}
    for bank in ("AB", "ABC"):
        d = Policy("carry", bank).hardware
        second = floor(2*(d.window-d.hours)/service) if service else 32
        bounds[bank] = min(d.slots[-1], 32+second)
    return dict(inspection=inspection_audit(), carrier_cases=queue_audit(),
                station_cases=station_audit(), terminal_upper_bounds=bounds)
