"""Fresh paired potential outcomes, stratified by a single outage position."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from research.v6.phase17.audit import audit, require
from simulator.v6.phase11.study import inputs_for, draws
from simulator.v6.phase15.engine import MODES, RESERVES, matched

DIR = Path(__file__).resolve().parent
PLAN = json.loads((DIR/"plan.json").read_text())
COUNTS = DIR/"counts.json"
LABELS = ("nominal", "degraded", "severe", "common", "expensive")
TIMES = (0, 1, 20)


def block(job):
    label, i = job
    seed, n = PLAN["seed"], PLAN["block"]
    inputs, case = inputs_for(seed, label, i, n)
    events = draws(seed, i, n)
    uniforms = np.random.default_rng([seed, i, 14]).random((2, n, RESERVES))
    # Preassign balanced strata independently of mission outcomes.
    boundary = np.arange(n) % 5 + 1
    route = "both" if label == "expensive" else "original"
    cells, trace = {}, []
    for _, h, joint, _, peak in matched(inputs, case, events, uniforms, boundary, [route]):
        require(peak <= 66540, "budget exceeded")
        trace.append(np.column_stack([joint[m] for m in MODES]))
        if h == 0:
            cells["none"] = [int(joint[m].sum()) for m in MODES]
        else:
            for g in range(1, 6):
                cells[f"{h}h_G{g}"] = [int(joint[m][boundary == g].sum()) for m in MODES]
    bits = np.packbits(np.hstack(trace), axis=1, bitorder="little")
    return label, cells, bits.tobytes()


def source():
    return {p.name: sha256(p.read_bytes()).hexdigest() for p in (Path(__file__), DIR/"plan.json")}


def run(execute):
    audit()
    n, step = PLAN["n"], PLAN["block"]
    require(n % step == 0 and step % 5 == 0 and PLAN["seed"] > 61701, "invalid sampling plan")
    jobs = ((s, i) for s in LABELS for i in range(n//step))
    totals = {s: {} for s in LABELS}
    digest = {s: sha256() for s in LABELS}
    for s, rows, trace in execute(block, jobs):
        digest[s].update(trace)
        for key, values in rows.items():
            cells = totals[s].setdefault(key, dict.fromkeys(MODES, 0))
            for m, k in zip(MODES, values, strict=True):
                cells[m] += k
    return dict(source=source(), counts=totals, trace={s: d.hexdigest() for s, d in digest.items()})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("run", "check"))
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        data = run(pool.map)
    if args.action == "check":
        require(data == json.loads(COUNTS.read_text()), "conditional replay mismatch")
        print("PASS  Phase 18 counts and ordered outcome digests reproduced.")
    else:
        print(json.dumps(data, indent=2, allow_nan=False))
