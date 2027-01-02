"""Fixed Phase 20 production confirmation and matched response sensitivities."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from math import fsum
from pathlib import Path

import numpy as np

from research.v6.phase10.audit.polytope import OUTAGES, score
from research.v6.phase17.audit import require
from research.v6.phase18.stress import FIELDS, PLAN as STRESS, weights
from research.v6.phase19.sample import LABELS, COUNTS as PRIOR, source
from simulator.v6.phase7.stress import bounds, decision
from simulator.v6.phase11.study import inputs_for, draws
from simulator.v6.phase19.engine import RESERVES
from simulator.v6.phase20.response import MODES, POLICY, paired

DIR = Path(__file__).resolve().parent
PLAN = json.loads((DIR/"plan.json").read_text())
COUNTS = DIR/"counts.json"
REPORT = DIR/"grid.csv"
FRACTIONS = [PLAN["primary"], *PLAN["sensitivity"]]
TAIL = PLAN["alpha"]/(2*len(LABELS)*11*len(MODES)*len(FRACTIONS))


def verify_lock():
    require(source() == json.loads(PRIOR.read_text())["source"], "Phase 19 inputs changed")
    raw = (DIR/"lock.json").read_bytes()
    for name, digest in json.loads(raw).items():
        require(sha256((DIR.parents[2]/name).read_bytes()).hexdigest() == digest, name)
    require(PLAN["policy"] == list(POLICY) and PLAN["primary"] == 1, "policy")
    require(PLAN["n"] % PLAN["block"] == PLAN["block"] % 5 == 0, "strata")
    return sha256(raw).hexdigest()


def block(job):
    s, i, seed, n = job
    inputs, case = inputs_for(seed, s, i, n)
    events = draws(seed, i, n)
    u = np.random.default_rng([seed, i, 14]).random((2, n, RESERVES))
    carrier = "both" if s == "expensive" else "original"
    trace, rows = [], {}
    for r, bits in paired(inputs, case, events, u, np.arange(n)%5+1, carrier, PLAN["sensitivity"]):
        trace.append(bits.reshape(n, -1))
        rows[str(r), "none"] = bits[:, 0].sum(axis=0)
        for j, h in enumerate((1, 20), 1):
            for g in range(1, 6):
                rows[str(r), f"{h}h_G{g}"] = bits[g-1::5, j].sum(axis=0)
    return s, rows, np.packbits(np.hstack(trace), axis=1, bitorder="little").tobytes()


def run(execute):
    digest = verify_lock()
    step = PLAN["block"]
    jobs = ((s, i, PLAN["seed"], step) for s in LABELS for i in range(PLAN["n"]//step))
    traces = {s: sha256() for s in LABELS}
    totals = {}
    for s, rows, trace in execute(block, jobs):
        traces[s].update(trace)
        for (r, k), v in rows.items():
            totals.setdefault((s, r, k), np.zeros_like(v))[:] += v
    counts = {s: {str(r): {} for r in FRACTIONS} for s in LABELS}
    for (s, r, k), v in totals.items():
        counts[s][r][k] = v.tolist()
    return dict(lock=digest, plan=PLAN, modes=list(MODES), counts=counts,
                trace={s: d.hexdigest() for s, d in traces.items()})


def grid(data):
    require(data["lock"] == verify_lock() and data["plan"] == PLAN, "protocol changed")
    require(data["modes"] == list(MODES) and set(data["counts"]) == set(LABELS), "coverage")
    for s, rules in data["counts"].items():
        require(set(rules) == set(map(str, FRACTIONS)), "response grid")
        for r, rows in rules.items():
            cells = {}
            for key, counts in rows.items():
                n = PLAN["n"] if key == "none" else PLAN["n"]//5
                cells[key] = {m: bounds(k, n, TAIL) for m, k in zip(MODES, counts, strict=True)}
            for workshop, params in STRESS["workshop"].items():
                w = weights(*params)
                require(w.keys() == cells.keys(), "incomplete strata")
                x = {f: {m: fsum(p*cells[k][m][f] for k, p in w.items()) for m in MODES}
                     for f in FIELDS}
                for clearance, design in STRESS["clearance"].items():
                    row = {f: score(x[f], OUTAGES[s], tuple(design)) for f in FIELDS}
                    row["status"] = decision(row["lower"], row["upper"], PLAN["target"])
                    yield s, r, workshop, clearance, row


def table(data):
    yield "scenario,fraction,workshop,clearance,rate,lower,upper,status"
    for s, r, w, c, x in grid(data):
        values = ",".join(f"{x[f]:.10f}" for f in FIELDS)
        yield f"{s},{r},{w},{c},{values},{x['status']}"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("run", "check", "grid"))
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    if args.action == "grid":
        print("\n".join(table(json.loads(COUNTS.read_text()))))
    else:
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            data = run(pool.map)
        if args.action == "check":
            require(data == json.loads(COUNTS.read_text()), "counts or trace changed")
            print("PASS  Phase 20 counts and ordered traces reproduced.")
        else:
            print(json.dumps(data, indent=2, allow_nan=False))
