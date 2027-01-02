"""Fresh conditional missions using the frozen Phase 8 policy and random streams."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from ..capacity import P6, ROOT
from ..lineage import P3, PHASE, PLAN, sample
from ..logistics import Case, P4
from ..phase6 import P5, observations
from ..phase7.stress import bounds
from ..phase8.emergency import MODES, PLAN7, PLAN8, provision
from ..phase8.study import LOCK as LOCK8, arms, manifest, outage
from .power import report

DIR = ROOT/"phase9"
PLAN9 = json.loads((DIR/"plan.json").read_text())
LOCK = DIR/"lock.json"
RESULTS = DIR/"results.json"


def freeze():
    prev = json.loads(LOCK8.read_text())
    choice = prev["selected"]
    if manifest() != prev["files"] or (choice["modules"], choice["cutoff"]) != (2, 0):
        raise ValueError("Phase 8 lock changed")
    if any(PLAN9["stress_seed"] == v for plan in (PLAN, PHASE, P3, P4, P5, P6, PLAN7, PLAN8)
           for k, v in plan.items() if k.endswith("seed")):
        raise ValueError("reused seed")
    files = [*sorted(Path(__file__).parent.glob("*.py")), LOCK8, DIR/"plan.json", DIR/"PROTOCOL.md"]
    return dict(files={str(f.relative_to(ROOT.parents[1])): sha256(f.read_bytes()).hexdigest()
                       for f in files}, selected=choice, plan=PLAN9)


def block(job):
    seed, label, index, size = job
    cfg = P6["scenarios"][label]
    case = Case(cfg["copy"], cfg["scale"], 1., 2.5)
    regime = P5["regimes"][cfg["regime"]]
    data = sample(seed, index, size, regime["rho"])
    inputs = observations(data, seed, index, case, regime)
    counts = {}
    for mode, regular, reserve in zip(MODES, (2, 1, 1, 0), (0, 0, 1, 2), strict=True):
        eligible, binary, three = arms(provision(2)[0], inputs, case,
                                       np.full(size, regular), np.full(size, reserve))
        counts[mode] = int(np.where(eligible, binary["joint"], three["joint"]).sum())
    return label, counts


def run(execute=map):
    if freeze() != json.loads(LOCK.read_text()):
        raise ValueError("Phase 9 lock mismatch")
    n, step = PLAN9["n"], PLAN9["block"]
    rows = {label: Counter() for label in P6["scenarios"]}
    jobs = ((PLAN9["stress_seed"], label, idx, min(step, n-start))
            for label in rows for idx, start in enumerate(range(0, n, step)))
    for label, counts in execute(block, jobs):
        rows[label].update(counts)
    alpha = PLAN9["alpha"]/(2*len(rows)*len(MODES))
    results = {}
    for key, counts in rows.items():
        cells = {m: dict(successes=k, **bounds(k, n, alpha)) for m, k in counts.items()}
        results[key] = report(cells, outage(key), PLAN9)
    return dict(plan=PLAN9, tail=alpha, scenarios=results)
