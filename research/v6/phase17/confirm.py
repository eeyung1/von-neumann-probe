"""Fixed-design simulation. Verify the committed inputs before drawing."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
import scipy

from benchmarks.__main__ import compare
from research.v6.phase10.audit.polytope import DESIGN, OUTAGES, score
from research.v6.phase10.verify_evidence import require
from simulator.v6.phase7.stress import bounds, decision
from simulator.v6.phase11.study import inputs_for, draws
from simulator.v6.phase15.engine import ARM, MODES, RESERVES, matched
from simulator.v6.phase15.study import PLAN as PRIOR, RESULTS as PILOT, files

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PLAN = json.loads((HERE/"plan.json").read_text())
LOCK = HERE/"lock.json"
RESULTS = HERE/"results.json"
N = PLAN["missions_per_scenario"]
TAIL = PLAN["alpha"]/(2*len(MODES)*len(OUTAGES))


def verify():
    lock = json.loads(LOCK.read_text())
    require(sys.version_info[:2] == (3, 12) and np.__version__ == "2.3.5"
            and scipy.__version__ == "1.17.0", "use Python 3.12 and pinned dependencies")
    for name, digest in lock.items():
        require(sha256((ROOT/name).read_bytes()).hexdigest() == digest, "input changed: "+name)
    require(files() == json.loads(PILOT.read_text())["files"], "Phase 15 inputs changed")
    require(PLAN["scenarios"] == list(OUTAGES) and PLAN["modes"] == list(MODES)
            and PLAN["design"] == list(DESIGN), "model mismatch")
    require(PLAN["shock"] == PRIOR["shock_per_boundary"] and PLAN["restart_wh"] == PRIOR["restart_wh"]
            and PLAN["restart_success"] == PRIOR["primary"]["recovery"]
            and PLAN["restart_hours"] == PRIOR["primary"]["restart_hours"]
            and PLAN["expensive_route"] == PRIOR["primary"]["expensive_route"], "policy mismatch")
    require((ARM.cost, ARM.success, ARM.reserve_success, ARM.retain, ARM.late, ARM.reserve_late)
            == (2000, .995, .995, .99, 0., 0.), "incorrect activation policy")
    require(N == 2000000 and PLAN["block"] == 2500 and PLAN["seed"] == 61701, "incorrect run")
    return sha256(LOCK.read_bytes()).hexdigest()


def shocks(hits, uniform):
    count = hits.sum(axis=1)
    first = hits.argmax(axis=1)+1
    reset = (count == 1) & (uniform < PLAN["restart_success"])
    return count, first, reset


def trace(hits, reset, outcome):
    return np.column_stack((np.packbits(hits, axis=1, bitorder="little")[:, 0],
                            reset.astype(np.uint8),
                            np.packbits(outcome, axis=1, bitorder="little")[:, 0])).tobytes()


def block(job):
    s, i, seed, n = job
    inputs, case = inputs_for(seed, s, i, n)
    events = draws(seed, i, n)
    uniforms = np.random.default_rng([seed, i, 14]).random((2, n, RESERVES))
    hits = np.column_stack([event.blackout < PLAN["shock"] for event in events])
    count, first, reset = shocks(hits, np.random.default_rng([seed, i, 17]).random(n))
    route = PLAN["expensive_route"] if s == "expensive" else "original"
    outcome = np.zeros((n, len(MODES)), bool)
    peak = 0
    for _, h, joint, _, spent in matched(inputs, case, events, uniforms, first, [route]):
        selected = count == 0 if h == 0 else reset
        for j, m in enumerate(MODES):
            outcome[:, j] |= selected & joint[m]
        peak = max(peak, spent)
        if h == PLAN["restart_hours"]:
            break
    return s, i, trace(hits, reset, outcome), peak


def mission(counts, s):
    cells = {m: bounds(k, N, TAIL) for m, k in counts.items()}
    def evaluate(design):
        x = {f: score({m: cell[f] for m, cell in cells.items()}, OUTAGES[s], tuple(design))
             for f in ("rate", "lower", "upper")}
        x["status"] = decision(x["lower"], x["upper"], PLAN["target"])
        return x
    primary = evaluate(PLAN["design"])
    f = PLAN["shock"]
    penalty = 5*f*(1-f)**4*(1-PLAN["restart_success"])
    return dict(primary=primary, stress=evaluate(PLAN["stress"]),
                concentrated_lower=max(0., primary["lower"]-penalty))


def run(execute):
    digest = verify()
    step, seed = PLAN["block"], PLAN["seed"]
    jobs = ((s, i, seed, step) for s in OUTAGES for i in range(N//step))
    rows = {}
    for s, i, raw, peak in execute(block, jobs):
        if i == 0:
            sequence = sha256()
            totals = np.zeros(4, dtype=np.int64)
            states = np.zeros(4, dtype=np.int64)
            maximum = 0
        sequence.update(raw)
        x = np.frombuffer(raw, np.uint8).reshape(step, 3)
        k = np.unpackbits(x[:, :1], axis=1).sum(axis=1)
        states += [(k == 0).sum(), x[:, 1].sum().item(),
                   ((k == 1) & (x[:, 1] == 0)).sum(), (k > 1).sum()]
        totals += np.unpackbits(x[:, 2:], axis=1, bitorder="little")[:, :4].sum(axis=0, dtype=np.int64)
        maximum = max(maximum, peak)
        if i+1 == N//step:
            require(states.sum() == N and all(totals <= states[0]+states[1]), "invalid partition")
            counts = dict(zip(MODES, totals.tolist(), strict=True))
            events = dict(zip(("none", "restored", "failed", "multiple"), states.tolist(), strict=True))
            rows[s] = dict(counts=counts, shocks=events, trace_sha256=sequence.hexdigest(),
                           reserved_peak_wh=maximum, **mission(counts, s))
    require(list(rows) == list(OUTAGES), "incomplete run")
    return dict(plan=PLAN, manifest_sha256=digest, tail=TAIL, results=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("verify", "run", "check"))
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    if args.action == "verify":
        print("Verified manifest", verify())
    else:
        if args.action == "run":
            require(not RESULTS.exists(), "archive exists, use check")
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            data = run(pool.map)
        if args.action == "check":
            compare(data, json.loads(RESULTS.read_text()))
            print("PASS  Counts, shock partitions, ordered traces and bounds reproduced.")
        else:
            print(json.dumps(data, indent=2, allow_nan=False))
