"""Stratify by zero or one shock and minimize after mixing service outcomes."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from research.v6.phase10.audit.polytope import OUTAGES, score
from research.v6.phase10.verify_evidence import require
from ..design import ROOT
from ..phase7.stress import bounds, decision
from ..phase8.emergency import MODES
from ..phase11.study import inputs_for
from ..phase11.workshops import draws
from ..phase14.study import RESULTS as PREVIOUS, files as previous_files
from .engine import DIR, PLAN, RESERVES, check_budget, matched

RESULTS = DIR/"results.json"
ROUTES = {s: tuple(PLAN["routes"]) if s == "expensive" else ("original",) for s in OUTAGES}
TIMES = (0, *PLAN["restart_hours"])
TAIL = PLAN["alpha"]/(2*len(MODES)*len(TIMES)*sum(map(len, ROUTES.values())))


def files():
    require(previous_files() == json.loads(PREVIOUS.read_text())["files"], "Phase 14 changed")
    require(PLAN["seed"] > 61402 and PLAN["exploratory"], "invalid stream")
    for hours in PLAN["restart_hours"]:
        check_budget(hours)
    paths = [*Path(__file__).parent.glob("*.py"), DIR/"plan.json", PREVIOUS]
    return {str(f.relative_to(ROOT.parents[1])): sha256(f.read_bytes()).hexdigest()
            for f in sorted(paths)}


def weights(f, r):
    if not (0 <= f <= 1 and 0 <= r <= 1):
        raise ValueError("invalid outage or recovery probability")
    return (1-f)**5, 5*f*(1-f)**4*r


def mission(cells, label, hours, recovery):
    if (hours == 0) != (recovery == 0):
        raise ValueError("use zero hours only for permanent loss")
    a, b = weights(PLAN["shock_per_boundary"], recovery)
    result = {}
    for field in ("rate", "lower", "upper"):
        combined = {m: a*cells[0][m][field]+b*cells[hours][m][field] for m in MODES}
        result[field] = score(combined, OUTAGES[label])
    result["status"] = decision(result["lower"], result["upper"], .95)
    return result


def summarize(strata, label):
    cells = {h: {m: bounds(k, PLAN["n"], TAIL) for m, k in row["counts"].items()}
             for h, row in strata.items()}
    result = {"permanent": mission(cells, label, 0, 0)}
    for h in PLAN["restart_hours"]:
        for r in PLAN["recovery"]:
            result[f"{h}h_{r:g}"] = mission(cells, label, h, r)
    return result


def block(job):
    label, i, n = job
    seed = PLAN["seed"]
    inputs, case = inputs_for(seed, label, i, n)
    events = draws(seed, i, n)
    uniforms = np.random.default_rng([seed, i, 14]).random((2, n, RESERVES))
    boundary = np.random.default_rng([seed, i, 15]).integers(1, 6, n)
    result, reference = {}, {}
    for route, hours, joint, moves, peak in matched(inputs, case, events, uniforms, boundary, ROUTES[label]):
        if route == "original":
            reference[hours] = joint
        counts = {m: int(x.sum()) for m, x in joint.items()}
        wins = {m: int((x & ~reference[hours][m]).sum()) for m, x in joint.items()}
        losses = {m: int((~x & reference[hours][m]).sum()) for m, x in joint.items()}
        result[route, hours] = (dict(counts=counts, moves=moves, wins=wins, losses=losses), peak)
    return label, result


def run(execute=map):
    manifest = files()
    n, size = PLAN["n"], PLAN["block"]
    jobs = ((s, i, min(n-start, size)) for s in OUTAGES for i, start in enumerate(range(0, n, size)))
    totals, peaks = {}, Counter()
    for s, data in execute(block, jobs):
        for (route, hours), (rows, peak) in data.items():
            key = s, route, hours
            peaks[key] = max(peaks[key], peak)
            for field, row in rows.items():
                totals.setdefault((key, field), Counter()).update(row)
    results = {}
    for s, routes in ROUTES.items():
        results[s] = {}
        for route in routes:
            strata = {}
            for h in TIMES:
                key = s, route, h
                row = {k: dict(totals[key, k]) for k in ("counts", "wins", "losses", "moves")}
                for m in MODES:
                    base = totals[(s, "original", h), "counts"][m]
                    require(row["counts"][m]-base == row["wins"][m]-row["losses"][m], "pair totals")
                strata[h] = dict(peak_wh=peaks[key], **row)
            results[s][route] = dict(strata={str(k): v for k, v in strata.items()},
                                     mission=summarize(strata, s))
    return dict(plan=PLAN, files=manifest, tail=TAIL, results=results)
