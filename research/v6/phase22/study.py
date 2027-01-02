"""Paired G2 and G3 replacement study."""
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
from research.v6.phase20.recovery import intersection
from research.v6.phase21.study import LABELS, manifest as previous
from simulator.v6.phase7.stress import bounds, decision
from simulator.v6.phase11.study import inputs_for, draws
from simulator.v6.phase19.engine import RESERVES
from simulator.v6.phase21.response import MODES, paired
from simulator.v6.phase22.retry import interventions

DIR = Path(__file__).resolve().parent
PLAN = json.loads((DIR/"plan.json").read_text())
COUNTS = DIR/"counts.json"
REPORT = DIR/"grid.csv"
ARMS = [(name, price) for price in PLAN["penalties"] for name in PLAN["profiles"]]
TAIL = PLAN["alpha"]/(2*len(LABELS)*11*len(MODES)*len(ARMS)*len(PLAN['policies']))


def manifest():
    raw = (DIR/"lock.json").read_bytes()
    for name, digest in json.loads(raw).items():
        require(sha256((DIR.parents[2]/name).read_bytes()).hexdigest() == digest, name)
    require(previous() == json.loads((DIR.parent/"phase21/counts.json").read_text())["lock"],
            "Phase 21 source changed")
    require(PLAN["n"] % PLAN["block"] == PLAN["block"] % 5 == 0, "strata")
    return sha256(raw).hexdigest()


def block(job):
    s, i, seed, n = job
    inputs, case = inputs_for(seed, s, i, n)
    events = draws(seed, i, n)
    u = np.random.default_rng([seed, i, 14]).random((2, n, RESERVES))
    carrier = "both" if s == "expensive" else "original"
    profiles, prices = PLAN["profiles"], PLAN["penalties"]
    actions = {name: (used, ok, data) for name, used, ok, data in
               interventions(inputs, case, events, u, profiles, prices)}
    trace, rows, paired_counts = [], {}, {}
    for name, price, base in paired(inputs, case, events, u, np.arange(n)%5+1, carrier, profiles, prices):
        used, accepted, out = actions[name]
        for policy in PLAN["policies"]:
            bits = base.copy()
            apply = (used > 0) if policy == "adaptive" else (used == 2) & (policy == "g2")
            bits[apply] = out[price][apply, None, :]
            trace.append(bits.reshape(n, -1))
            rows[policy, name, price, "none"] = bits[:, 0].sum(axis=0)
            for j, h in enumerate((1, 20), 1):
                for g in range(1, 6):
                    rows[policy, name, price, f"{h}h_G{g}"] = bits[g-1::5, j].sum(axis=0)
            if policy != "control":
                ref, now = base[:, 0, 0], bits[:, 0, 0]
                paired_counts[policy, name, price] = np.array([
                    apply.sum(), (apply & accepted).sum(), (now & ~ref).sum(), (ref & ~now).sum()])
    packed = np.packbits(np.hstack(trace), axis=1, bitorder="little")
    return s, rows, paired_counts, packed.tobytes()


def run(execute):
    digest = manifest()
    step = PLAN["block"]
    jobs = ((s, i, PLAN["seed"], step) for s in LABELS for i in range(PLAN["n"]//step))
    traces = {s: sha256() for s in LABELS}
    totals, changes = {}, {}
    for s, rows, paired_counts, trace in execute(block, jobs):
        traces[s].update(trace)
        for records, table in ((rows, totals), (paired_counts, changes)):
            for key, v in records.items():
                table.setdefault((s, *key), np.zeros_like(v))[:] += v
    counts, pairs = {}, {}
    for (s, policy, name, price, k), v in totals.items():
        counts.setdefault(policy, {}).setdefault(s, {}).setdefault(price, {}).setdefault(name, {})[k] = v.tolist()
    for (s, policy, name, price), v in changes.items():
        pairs.setdefault(policy, {}).setdefault(s, {}).setdefault(price, {})[name] = v.tolist()
    return dict(lock=digest, plan=PLAN, modes=list(MODES), counts=counts,
                no_shock_two=["attempts", "accepted", "wins", "losses"], pairs=pairs,
                trace={s: d.hexdigest() for s, d in traces.items()})


def grid(data):
    require(data["lock"] == manifest() and data["plan"] == PLAN, "protocol changed")
    require(data["modes"] == list(MODES) and set(data["counts"]) == set(PLAN["policies"]), "coverage")
    for policy, counts in data["counts"].items():
        require(set(counts) == set(LABELS), "scenarios")
        for key, row in surfaces(counts):
            yield (policy, *key), row


def surfaces(counts):
    for s, rates in counts.items():
        require({(r, p) for p in rates for r in rates[p]} == set(ARMS), "profile set")
        for name, price in ARMS:
            cells = {}
            for k, counts in rates[price][name].items():
                n = PLAN["n"] if k == "none" else PLAN["n"]//5
                cells[k] = {m: bounds(v, n, TAIL) for m, v in zip(MODES, counts, strict=True)}
            floors = {c: {k: score({m: x[m]["lower"] for m in MODES}, OUTAGES[s], tuple(d))
                          for k, x in cells.items()} for c, d in STRESS["clearance"].items()}
            for w, params in STRESS["workshop"].items():
                law = weights(*params)
                hits = weights(*params[:2], 1., 0.)
                require(law.keys() == cells.keys(), "missing stratum")
                joint = {f: {m: fsum(p*cells[k][m][f] for k, p in law.items()) for m in MODES}
                         for f in FIELDS}
                for c, design in STRESS["clearance"].items():
                    row = {f: score(joint[f], OUTAGES[s], tuple(design)) for f in FIELDS}
                    row["status"] = decision(row["lower"], row["upper"], PLAN["target"])
                    # Phase 20 adverse assignment of reset failures and durations.
                    recovery, slow = params[2:]
                    floor = floors[c]
                    row["adverse"] = law["none"]*floor["none"] + fsum(
                        hits[f"1h_G{i}"]*intersection(recovery*share, floor[f"{h}h_G{i}"])
                        for i in range(1, 6) for h, share in ((1, 1-slow), (20, slow)))
                    yield (s, name, price, w, c), row


def table(data):
    yield "policy,scenario,profile,penalty,workshop,clearance,rate,lower,upper,adverse_lower,status"
    for key, x in grid(data):
        values = ",".join(f"{x[f]:.10f}" for f in (*FIELDS, "adverse"))
        yield f"{','.join(key)},{values},{x['status']}"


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
            print("PASS  Phase 22 counts and ordered outcomes reproduced.")
        else:
            print(json.dumps(data, separators=(",", ":"), allow_nan=False))
