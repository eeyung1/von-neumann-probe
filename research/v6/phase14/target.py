"""Independent fixed-size follow-up to the exploratory nine-arm pilot."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from benchmarks.__main__ import compare
from research.v6.phase10.audit.polytope import OUTAGES, score
from research.v6.phase10.verify_evidence import require
from simulator.v6.phase7.stress import bounds, decision
from simulator.v6.phase11.study import inputs_for
from simulator.v6.phase11.workshops import draws
from simulator.v6.phase14.study import (
    ARMS, DIR, MODES, PLAN, RESERVES, RESULTS, evaluate, files)

PROTOCOL = DIR/"target.json"
TARGET = json.loads(PROTOCOL.read_text())
OUTPUT = DIR/"target-results.json"
TAIL = TARGET["alpha"]/(2*len(OUTAGES)*len(MODES))


def block(job):
    s, i = job
    seed, n = TARGET["seed"], TARGET["block"]
    inputs, case = inputs_for(seed, s, i, n)
    events = draws(seed, i, n)
    uniforms = np.random.default_rng([seed, i, 14]).random((2, n, RESERVES))
    result, spent = evaluate(inputs, case, ARMS[TARGET["arm"]], events, uniforms)
    return s, np.array([int(result[m].sum()) for m in MODES]), int(spent.max())


def fatal_limit(q):
    """Maximum independent fatal probability per boundary at target 0.95."""
    return None if q < .95 else 1-(.95/q)**.2


def report(counts, s):
    survival = (1-TARGET["fatal_per_boundary"])**5
    cells = {m: bounds(k, TARGET["n"], TAIL) for m, k in counts.items()}
    conditional = {f: score({m: cells[m][f] for m in MODES}, OUTAGES[s])
                   for f in ("rate", "lower", "upper")}
    joint = {f: v*survival for f, v in conditional.items()}
    joint["status"] = decision(joint["lower"], joint["upper"], .95)
    limits = {f: fatal_limit(v) for f, v in conditional.items()}
    return dict(counts=counts, conditional=conditional, joint=joint, fatal_limit=limits)


def run(execute):
    require(files() == json.loads(RESULTS.read_text())["files"], "pilot changed")
    require(TARGET["seed"] > PLAN["seed"] and TARGET["scenarios"] == list(OUTAGES),
            "target stream or scenarios")
    blocks, extra = divmod(TARGET["n"], TARGET["block"])
    require(blocks > 0 and extra == 0, "incomplete block")
    totals = {s: np.zeros(len(MODES), dtype=np.int64) for s in OUTAGES}
    peak = 0
    jobs = ((s, i) for s in OUTAGES for i in range(blocks))
    for s, counts, spent in execute(block, jobs):
        totals[s] += counts
        peak = max(peak, spent)
    rows = {s: report(dict(zip(MODES, row.tolist(), strict=True)), s) for s, row in totals.items()}
    hashes = {f.name: sha256(f.read_bytes()).hexdigest() for f in (Path(__file__), PROTOCOL, RESULTS)}
    return dict(protocol=TARGET, files=hashes, tail=TAIL, peak_wh=peak, results=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("run", "check"))
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        output = run(pool.map)
    if args.action == "check":
        compare(output, json.loads(OUTPUT.read_text()))
        print("PASS  Phase 14 fixed-size follow-up reproduced.")
    else:
        print(json.dumps(output, indent=2, allow_nan=False))
