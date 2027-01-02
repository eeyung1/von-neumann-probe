"""Price a local start fallback inside each original clearance outage state."""
from functools import lru_cache
import json
from math import fsum

from research.v6.phase10.audit.polytope import STATES, OUTAGES, distributions
from research.v6.phase18.stress import weights
from simulator.v6.phase7.stress import bounds, decision
from .sample import COUNTS, DIR, LABELS, MODES, OLD, PLAN, require, source

TAIL = PLAN["alpha"]/(2*len(LABELS)*11*len(MODES)*len(PLAN["rules"]))
REPORT = DIR/"grid.csv"
FIELDS = ("rate", "lower", "upper")


@lru_cache(None)
def projection(p, design, coverage):
    """Coverage is conditional on common command loss, before path-specific faults."""
    if not 0 <= coverage <= 1:
        raise ValueError("invalid fallback coverage")
    d, lam, q = design
    t = .98-q
    rows = []
    for masses in distributions(p, d):
        row = dict.fromkeys(MODES, 0.)
        for (a, b, h), mass in zip(STATES, masses, strict=True):
            mass = float(mass)
            down = ((1-lam)*d+lam*h)*(1-coverage)
            if a+b == 0:
                row["two"] += mass
            elif a+b == 1:
                mixed = (1-down)*(1-(1-t)**2)
                row["mixed"] += mass*mixed
                row["one"] += mass*(1-mixed)
            else:
                # Both modules needed. One can clear only 16 parent lines.
                row["island"] += mass*(1-down)*t*t
        require(min(row.values()) >= 0 and sum(row.values()) <= 1+1e-12, "service mass")
        rows.append(row)
    return rows


def intervals(rows):
    results = {}
    for k, values in rows.items():
        n = PLAN["n"] if k == "none" else PLAN["n"]//5
        results[k] = {m: bounds(count, n, TAIL)
                      for m, count in zip(MODES, values[0], strict=True)}
    return results


def grid(data):
    require(data["source"] == source() and data["modes"] == list(MODES), "sampling source")
    for s, rules in data["counts"].items():
        for rule, cells in rules.items():
            estimates = intervals(cells)
            for workshop, params in OLD["workshop"].items():
                w = weights(*params)
                require(w.keys() == estimates.keys(), "missing conditional cells")
                joint = {f: {m: fsum(p*estimates[k][m][f] for k, p in w.items())
                             for m in MODES} for f in FIELDS}
                for clearance, design in OLD["clearance"].items():
                    for coverage in PLAN["coverage"] if rule == "local" else [0.]:
                        vertices = projection(OUTAGES[s], tuple(design), coverage)
                        result = {f: min(fsum(v[m]*joint[f][m] for m in MODES)
                                         for v in vertices) for f in FIELDS}
                        result["status"] = decision(result["lower"], result["upper"], .95)
                        yield s, rule, workshop, clearance, coverage, result


def table(data):
    yield "scenario,rule,workshop,clearance,coverage,rate,lower,upper,status"
    for s, rule, w, c, k, x in grid(data):
        values = ",".join(f"{x[f]:.10f}" for f in FIELDS)
        yield f"{s},{rule},{w},{c},{k:g},{values},{x['status']}"


if __name__ == "__main__":
    print("\n".join(table(json.loads(COUNTS.read_text()))))
