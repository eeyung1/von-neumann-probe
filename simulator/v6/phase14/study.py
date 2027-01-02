"""Held-out activation screen with independent fatal losses integrated exactly."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from research.v6.phase10.audit.polytope import OUTAGES, score
from research.v6.phase10.verify_evidence import require
from ..capacity import ROOT
from ..phase7.stress import bounds, decision
from ..phase8.emergency import MODES
from ..phase11.study import inputs_for
from ..phase11.workshops import draws
from ..phase13.control import RESERVES
from ..phase13.study import RESULTS as PREVIOUS, files as previous_files
from .engine import Arm, evaluate

DIR = ROOT/"phase14"
RESULTS = DIR/"results.json"
PLAN = json.loads((DIR/"plan.json").read_text())
ARMS = {k: Arm(**(PLAN["baseline"] | v)) for k, v in PLAN["arms"].items()}
TAIL = PLAN["alpha"]/(2*len(OUTAGES)*len(MODES)*len(ARMS))


def files():
    prev = json.loads(PREVIOUS.read_text())
    require(prev["files"] == previous_files(), "Phase 13 changed")
    require(PLAN["seed"] > prev["plan"]["test_seed"] and PLAN["exploratory"], "pilot seed")
    paths = [*Path(__file__).parent.glob("*.py"), DIR/"plan.json", PREVIOUS]
    return {str(f.relative_to(ROOT.parents[1])): sha256(f.read_bytes()).hexdigest()
            for f in sorted(paths)}


def mission(cells, label):
    estimates = {m: bounds(k, PLAN["n"], TAIL) for m, k in cells.items()}
    conditional = {k: score({m: estimates[m][k] for m in MODES}, OUTAGES[label])
                   for k in ("rate", "lower", "upper")}
    survival = (1-PLAN["fatal_per_boundary"])**5
    joint = {k: v*survival for k, v in conditional.items()}
    joint["status"] = decision(joint["lower"], joint["upper"], .95)
    return dict(conditional=conditional, joint=joint)


def block(job):
    label, i, n = job
    seed = PLAN["seed"]
    inputs, case = inputs_for(seed, label, i, n)
    events = draws(seed, i, n)
    uniforms = np.random.default_rng([seed, i, 14]).random((2, n, RESERVES))
    result = {}
    for key, arm in ARMS.items():
        outcomes, spent = evaluate(inputs, case, arm, events, uniforms)
        result[key] = ({m: int(x.sum()) for m, x in outcomes.items()}, int(spent.max()))
    return label, result


def run(execute=map):
    manifest = files()
    n, size = PLAN["n"], PLAN["block"]
    counts = {(s, a): Counter() for s in OUTAGES for a in ARMS}
    peak = Counter()
    jobs = ((s, i, min(n-start, size)) for s in OUTAGES
            for i, start in enumerate(range(0, n, size)))
    for label, result in execute(block, jobs):
        for key, (cells, spent) in result.items():
            counts[label, key].update(cells)
            peak[label, key] = max(peak[label, key], spent)
    results = {}
    for key in ARMS:
        results[key] = {}
        for label in OUTAGES:
            cells = dict(counts[label, key])
            results[key][label] = dict(counts=cells, peak_wh=peak[label, key],
                                       **mission(cells, label))
    return dict(plan=PLAN, files=manifest, tail=TAIL, results=results)
