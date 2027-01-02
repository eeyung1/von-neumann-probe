"""Independent check of the archive and fresh stress grid, with physical limits."""
import json
from math import ceil, isclose, log, log1p

from scipy.stats import beta

from research.v6.phase10.screen import BACKUP, lower_bound
from research.v6.phase10.verify_evidence import interval, require
from research.v6.phase10.workshops.accounting import single_source
from research.v6.phase17.audit import audit
from simulator.v6.adaptive import budget
from simulator.v6.phase8.emergency import provision
from simulator.v6.phase11.study import inputs_for
from simulator.v6.phase13.control import BUDGET
from simulator.v6.phase15.engine import ARM, route
from .sample import COUNTS, PLAN, source
from .stress import RESULTS

MODES = ("two", "one", "mixed", "island")


def simple_weights(f, rho):
    """Closed form for zero hits and the two edge and three interior singleton masses."""
    if rho == "paired":
        return 1-2.5*f, [0.]*5
    stay = 1-f*(1-rho)
    leave = (1-f)*(1-rho)
    edge = f*leave*stay**3
    middle = (1-f)*stay**2*f*(1-rho)*leave
    return (1-f)*stay**4, [edge, middle, middle, middle, edge]


def check_surface(data, label, design, values):
    for field in ("rate", "lower", "upper"):
        direct = lower_bound(BACKUP[label], values[field], *design)
        require(isclose(direct, data[field], rel_tol=0., abs_tol=1e-10), "LP discrepancy")
    status = ("pass" if data["lower"] >= .95 else
              "below" if data["upper"] < .95 else "inconclusive")
    require(data["status"] == status, "decision")


def verify(data, counts):
    prior = audit()
    a = .05/440
    require(data["tail"] == a and counts["source"] == source(), "plan changed")
    require(set(data["fresh"]) == set(data["archive"]) == set(counts["counts"]) == set(BACKUP),
            "missing scenarios")
    require(PLAN["n"] == 2000000 and PLAN["seed"] == 61801, "stream")
    fields = ("rate", "lower", "upper")
    for s, rows in counts["counts"].items():
        require(len(rows) == 11, "strata")
        endpoints = {}
        for key, row in rows.items():
            n = 2000000 if key == "none" else 400000
            require(set(row) == set(MODES), "service modes")
            endpoints[key] = {}
            for m, k in row.items():
                require(0 <= k <= n, "invalid successes")
                endpoints[key][m] = dict(rate=k/n, lower=beta.ppf(a, k, n-k+1) if k else 0.,
                                         upper=beta.isf(a, k+1, n-k) if k < n else 1.)
        archived = {m: interval(k) for m, k in prior[s]["counts"].items()}
        for key, design in PLAN["clearance"].items():
            check_surface(data["archive"][s][key], s, design,
                          {z: {m: archived[m][z] for m in MODES} for z in fields})
        for name, (f, rho, r, slow) in PLAN["workshop"].items():
            none, only = simple_weights(f, rho)
            values = {}
            for z in fields:
                values[z] = {}
                for m in MODES:
                    served = sum(p*((1-slow)*endpoints[f"1h_G{g}"][m][z]
                                    +slow*endpoints[f"20h_G{g}"][m][z])
                                 for g, p in enumerate(only, 1))
                    values[z][m] = none*endpoints["none"][m][z]+r*served
            for k, design in PLAN["clearance"].items():
                check_surface(data["fresh"][s][name][k], s, design, values)
        if s == "degraded":
            upper = {m: endpoints["none"][m]["upper"] for m in MODES}
            no_shock = lower_bound(.15, upper, *PLAN["clearance"]["combined"])
    # Grant every path with at least one shock success. Five marginal risks
    # bound their union, independent of how the shock times cluster.
    return dict(no_shock_upper=no_shock, perfect_rescue_upper=.995*no_shock+.005)


def ledger():
    strategy, founder = provision(2)
    d = budget(strategy, False)[0]
    carrier = route(inputs_for(61800, "expensive", 0, 1)[1], "both", 3)
    power = single_source(d, 50)
    return dict(founder_kg=founder["kg"]+.05, activation_wh=BUDGET,
                restart_margin_wh=BUDGET-(BUDGET//ARM.cost)*ARM.cost-500,
                moved_slot=carrier.ledger(d), min_lines=power["terminal_lanes"],
                min_build_energy_kwh=power["build_kwh"], min_average_kw=power["mission_mean_kw"],
                one_supply_ceiling=power["one_supply_terminal_ceiling"],
                zero_failure_examples={str(p): ceil(log(.05)/log1p(-p)) for p in (.001, .01)})


if __name__ == "__main__":
    results = verify(json.loads(RESULTS.read_text()), json.loads(COUNTS.read_text()))
    print(json.dumps(dict(limits=results, resources=ledger()), indent=2))
