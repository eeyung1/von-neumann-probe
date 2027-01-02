"""Paired Phase 19 evaluation, keeping Phase 18's timing strata and stress grid."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from research.v6.phase17.audit import audit, require
from research.v6.phase18.sample import LABELS, PLAN as OLD, source as old_source, COUNTS as OLD_COUNTS
from simulator.v6.phase11.study import inputs_for, draws
from simulator.v6.phase19.engine import evaluate, MODES, RESERVES

DIR = Path(__file__).resolve().parent
PLAN = json.loads((DIR/"plan.json").read_text())
COUNTS = DIR/"counts.json"


def source():
    audit()
    require(old_source() == json.loads(OLD_COUNTS.read_text())["source"], "Phase 18 changed")
    pilot = json.loads((DIR/"pilot.json").read_text())
    require(PLAN["seed"] > pilot["seed"] > OLD["seed"], "stream overlap")
    require(PLAN["block"] == OLD["block"] and PLAN["n"] == OLD["n"], "strata changed")
    require(PLAN["rules"]["local"] == [pilot["prefix"], True] and
            PLAN["rules"]["production"] == [pilot["prefix"], False], "selection changed")
    root = DIR.parents[2]
    paths = [Path(__file__), DIR/"plan.json", DIR/"pilot.json", DIR/"pilot.py",
             DIR.parent/"phase18/plan.json", DIR.parent/"phase18/stress.py",
             root/"simulator/v6/phase19/engine.py"]
    return {str(p.relative_to(root)): sha256(p.read_bytes()).hexdigest() for p in paths}


def block(job):
    s, i = job
    n, seed = PLAN["block"], PLAN["seed"]
    inputs, case = inputs_for(seed, s, i, n)
    events = draws(seed, i, n)
    u = np.random.default_rng([seed, i, 14]).random((2, n, RESERVES))
    boundary = np.arange(n)%5+1
    carrier = "both" if s == "expensive" else "original"
    rows, trace, reference = {}, [], {}
    for rule, policy in PLAN["rules"].items():
        for h, x, peak in evaluate(inputs, case, events, u, boundary, carrier, policy):
            bits = np.column_stack([x[m] for m in MODES])
            trace.append(bits)
            if rule == "control":
                reference[h] = bits
            paired = np.stack([bits, bits & ~reference[h], reference[h] & ~bits], axis=1)
            if h == 0:
                rows[rule, "none"] = paired.sum(axis=0)
            else:
                for g in range(1, 6):
                    rows[rule, f"{h}h_G{g}"] = paired[g-1::5].sum(axis=0)
    return s, rows, np.packbits(np.hstack(trace), axis=1, bitorder="little").tobytes()


def run(execute):
    files = source()
    step = PLAN["block"]
    jobs = ((s, i) for s in LABELS for i in range(PLAN["n"]//step))
    digest = {s: sha256() for s in LABELS}
    totals = {}
    for s, rows, trace in execute(block, jobs):
        digest[s].update(trace)
        for (rule, k), v in rows.items():
            totals.setdefault((s, rule, k), np.zeros_like(v))[:] += v
    counts = {s: {rule: {} for rule in PLAN["rules"]} for s in LABELS}
    for (s, rule, k), v in totals.items():
        require(np.array_equal(v[0]-totals[s, "control", k][0], v[1]-v[2]), "pair totals")
        counts[s][rule][k] = v.tolist()
    return dict(source=files, modes=list(MODES), rows=["success", "win", "loss"], counts=counts,
                trace={s: d.hexdigest() for s, d in digest.items()})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("run", "check"))
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        data = run(pool.map)
    if args.action == "check":
        require(data == json.loads(COUNTS.read_text()), "counts or trace changed")
        print("PASS  Phase 19 held-out counts, paired differences and ordered traces reproduced.")
    else:
        print(json.dumps(data, indent=2, allow_nan=False))
