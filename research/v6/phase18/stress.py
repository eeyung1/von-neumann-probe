"""Broader workshop and clearance stress with fixed marginal shock models."""
from itertools import product
import json
from math import fsum

from research.v6.phase10.audit.polytope import OUTAGES, score
from research.v6.phase10.verify_evidence import interval, require
from research.v6.phase17.audit import audit
from simulator.v6.phase7.stress import bounds, decision
from .sample import COUNTS, DIR, LABELS, MODES, PLAN, TIMES, source

RESULTS = DIR/"results.json"
TAIL = PLAN["alpha"]/(2*len(LABELS)*len(MODES)*(1+5*(len(TIMES)-1)))
HISTORIES = tuple(product((0, 1), repeat=5))
FIELDS = ("rate", "lower", "upper")


def distribution(f, rho):
    """Stationary shocks, or an exchangeable fixed-marginal two-shock law."""
    if not 0 <= f <= 1:
        raise ValueError("invalid marginal")
    if rho == "paired":
        if f > .4:
            raise ValueError("pair probability exceeds one")
        return {x: {0: 1-2.5*f, 2: f/4}.get(sum(x), 0.) for x in HISTORIES}
    if not 0 <= rho <= 1:
        raise ValueError("invalid persistence")
    mass = {}
    for x in HISTORIES:
        prob = f if x[0] else 1-f
        for prev, now in zip(x, x[1:]):
            risk = rho*prev+(1-rho)*f
            prob *= risk if now else 1-risk
        mass[x] = prob
    return mass


def weights(f, rho, recovery, slow):
    if not (0 <= recovery <= 1 and 0 <= slow <= 1):
        raise ValueError("invalid recovery or delayed share")
    w = {}
    for history, p in distribution(f, rho).items():
        if sum(history) == 0:
            w["none"] = p
        if sum(history) == 1:
            g = history.index(1)+1
            w[f"1h_G{g}"] = p*recovery*(1-slow)
            w[f"20h_G{g}"] = p*recovery*slow
    return w


def conditional(rows, w):
    require(set(rows) == set(w), "incomplete strata")
    cells = {key: {m: bounds(k, PLAN["n"] if key == "none" else PLAN["n"]//5, TAIL)
                   for m, k in counts.items()} for key, counts in rows.items()}
    return {m: {field: fsum(p*cells[key][m][field] for key, p in w.items())
                for field in FIELDS} for m in MODES}


def surface(cells, s, design):
    x = {field: score({m: cells[m][field] for m in MODES}, OUTAGES[s], tuple(design))
         for field in FIELDS}
    x["status"] = decision(x["lower"], x["upper"], .95)
    return x


def run(data):
    require(data["source"] == source(), "sampling inputs changed")
    confirmed = audit()
    archive, grid = {}, {}
    for s in LABELS:
        prior = {m: interval(k) for m, k in confirmed[s]["counts"].items()}
        archive[s] = {k: surface(prior, s, design) for k, design in PLAN["clearance"].items()}
        grid[s] = {}
        for key, args in PLAN["workshop"].items():
            cells = conditional(data["counts"][s], weights(*args))
            grid[s][key] = {k: surface(cells, s, design) for k, design in PLAN["clearance"].items()}
    return dict(tail=TAIL, archive=archive, fresh=grid)


if __name__ == "__main__":
    print(json.dumps(run(json.loads(COUNTS.read_text())), indent=2, allow_nan=False))
