"""Paired Phase 11 pilot over the frozen Phase 10 outage distribution set."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from research.v6.phase10.audit.polytope import DESIGN, OUTAGES, score
from research.v6.phase10.verify_evidence import check_inputs, read, require
from ..adaptive import P5, observations
from ..capacity import P6, ROOT
from ..lineage import sample
from ..logistics import Case
from ..phase7.stress import bounds, decision
from ..phase8.emergency import MODES, provision
from ..phase8.study import arms, outage
from .mission import SERVICES, simulate
from .workshops import Policy, draws

DIR = ROOT/"phase11"
PLAN = json.loads((DIR/"plan.json").read_text())
RESULTS = DIR/"results.json"
POLICIES = {k: Policy(**p) for k, p in PLAN["policies"].items()}


def manifest():
    check_inputs(read("confirmation-lock.json"))
    require(PLAN["seed"] == 61101 and PLAN["exploratory"], "unexpected pilot stream")
    require(tuple(PLAN["outage_design"]) == DESIGN, "outage settings changed")
    require({k: outage(k) for k in P6["scenarios"]} == OUTAGES, "scenarios changed")
    require(POLICIES["reference"] == Policy(32, success=0), "control must never bind")
    files = [*Path(__file__).parent.glob("*.py"), DIR/"plan.json",
             ROOT/"phase10/audit/polytope.py", ROOT/"phase10/verify_evidence.py",
             ROOT/"phase10/evidence/confirmation-lock.json"]
    return {str(f.relative_to(ROOT.parents[1])): sha256(f.read_bytes()).hexdigest()
            for f in sorted(files)}


def inputs_for(seed, label, index, size):
    cfg = P6["scenarios"][label]
    regime = P5["regimes"][cfg["regime"]]
    case = Case(cfg["copy"], cfg["scale"], 1., 2.5)
    data = sample(seed, index, size, regime["rho"])
    return observations(data, seed, index, case, regime), case


def verify_control(inputs, case, results):
    """Compare individual mission outcomes with the original frozen engine."""
    size = len(inputs[-1])
    for mode, (normal, emergency) in SERVICES.items():
        choose, binary, three = arms(provision(2)[0], inputs, case,
                                     np.full(size, normal), np.full(size, emergency))
        for field in ("joint", "bad", "short"):
            original = np.where(choose, binary[field], three[field])
            require(np.array_equal(original, results[mode][field]),
                    f"control mismatch for {mode}/{field}")


def block(job):
    seed, label, index, size = job
    inputs, case = inputs_for(seed, label, index, size)
    events = draws(seed, index, size)
    counts = {}
    reference, control = simulate(inputs, case, POLICIES["reference"], events)
    verify_control(inputs, case, reference)
    for key, policy in POLICIES.items():
        if key == "reference":
            outcomes, metrics = reference, control
        else:
            outcomes, metrics = simulate(inputs, case, policy, events)
        counts[key, "fleet"] = {k: int(v.sum()) for k, v in metrics.items()}
        for mode, row in outcomes.items():
            joint = row["joint"]
            ref = reference[mode]["joint"]
            require(np.array_equal(joint, ~(row["bad"] | row["short"])), "bad partition")
            require(not (joint & metrics["fatal"]).any(), "success after fatal loss")
            counts[key, mode] = dict(successes=int(joint.sum()),
                                     short=int(row["short"].sum()), bad=int(row["bad"].sum()),
                                     overlap=int((row["bad"] & row["short"]).sum()),
                                     conforming=int(row["conforming"].sum()),
                                     wins=int((joint & ~ref).sum()), losses=int((ref & ~joint).sum()),
                                     passed_with_block=int((joint & metrics["blocked"]).sum()))
    return label, counts


def summarize(rows, n, alpha):
    tail = alpha/(2*len(OUTAGES)*len(MODES)*len(POLICIES))
    results = {}
    for label, p in OUTAGES.items():
        for key in POLICIES:
            cells = {}
            for mode in MODES:
                cell = rows[label, key, mode]
                k = cell["successes"]
                ref = rows[label, "reference", mode]["successes"]
                require(k-ref == cell["wins"]-cell["losses"], "paired totals")
                require(k == n-cell["short"]-cell["bad"]+cell["overlap"], "failure totals")
                cells[mode] = dict(**cell, **bounds(k, n, tail))
            mission = {field: score({m: cells[m][field] for m in MODES}, p)
                       for field in ("rate", "lower", "upper")}
            mission["status"] = decision(mission["lower"], mission["upper"], PLAN["target"])
            results.setdefault(key, {})[label] = dict(fleet=dict(rows[label, key, "fleet"]),
                                                      conditional=cells, mission=mission)
    return dict(tail=tail, policies=results)


def run(execute=map):
    hashes = manifest()
    n, step = PLAN["n"], PLAN["block"]
    jobs = ((PLAN["seed"], label, idx, min(step, n-start)) for label in OUTAGES
            for idx, start in enumerate(range(0, n, step)))
    rows = defaultdict(Counter)
    for label, counts in execute(block, jobs):
        for (key, mode), values in counts.items():
            rows[label, key, mode].update(values)
    return dict(plan=PLAN, files=hashes, **summarize(rows, n, PLAN["alpha"]))
