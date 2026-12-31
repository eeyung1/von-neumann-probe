"""Select on separate draws, lock, then confirm over the continuous uncertainty set."""
from collections import Counter
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

import numpy as np

from ..adaptive import simulate
from ..capacity import FOUNDER, ROOT, primitive_draws
from ..lineage import P3, PHASE, PLAN, sample
from ..logistics import Case, P4
from ..phase6 import P5, observations
from ..phase7.study import LOCK7, freeze
from ..phase7.stress import bounds, decision
from .emergency import DIR, E, MODES, P6, PLAN7, PLAN8, Router, corners, provision, rule, station_mix, trigger

LOCK = DIR/"lock.json"
RESULTS = DIR/"results.json"


def manifest():
    if freeze() != json.loads(LOCK7.read_text()):
        raise ValueError("parent study changed")
    files = [*sorted(Path(__file__).parent.glob("*.py")), LOCK7, DIR/"PROTOCOL.md", DIR/"plan.json"]
    seeds = [v for cfg in (PLAN, PHASE, P3, P4, P5, P6, PLAN7, PLAN8)
             for k, v in cfg.items() if k.endswith("seed")]
    if len(seeds) != len(set(seeds)) or min(PLAN8[k] for k in
            ("screen_n", "direct_n", "stress_n", "block")) < 1:
        raise ValueError("fresh seeds and positive samples required")
    return {str(f.relative_to(ROOT.parents[1])): sha256(f.read_bytes()).hexdigest() for f in files}


def arms(policy, inputs, case, normal, emergency):
    router = Router(inputs[2], normal, emergency)
    first, three = simulate(policy, False, inputs, case, station_rule=router)
    other, binary = simulate(policy, True, inputs, case, station_rule=router)
    if not np.array_equal(first, other):
        raise RuntimeError("founder history mismatch")
    return first.all(axis=1), binary, three


def block(job):
    stage, label, index, size, chosen = job
    cfg = P6["scenarios"][label]
    regime = P5["regimes"][cfg["regime"]]
    case = Case(cfg["copy"], cfg["scale"], 1., 2.5)
    pressure = not case.fits(FOUNDER)
    seed = PLAN8[stage+"_seed"]
    data = sample(seed, index, size, regime["rho"])
    inputs = observations(data, seed, index, case, regime)
    out = {}
    if stage == "direct":
        m = chosen["modules"]
        history, _ = primitive_draws(seed, index, size, P6["history"])
        failed = (history[:, :, 0] < regime["backup_outage"]).sum(axis=1)
        trigger_event = failed >= chosen["cutoff"]
        normal = 1+inputs[2][:, 2].astype(int)
        rng = np.random.default_rng([seed, index, 7])
        live = (rng.random((size, m)) >= E["failure"]).sum(axis=1)
        emergency = np.minimum(2-normal, live)
        released, binary, three = arms(provision(m)[0], inputs, case, normal, emergency)
        choose = released & (trigger_event | pressure)
        for field in ("joint", "repeated", "bad", "binary", "emergency_missions", "missed"):
            out[field] = int(np.where(choose, binary[field], three[field]).sum())
        out["triggers"] = int(trigger_event.sum())
        return label, out
    if stage not in ("screen", "stress"):
        raise ValueError("invalid stage")
    for m in PLAN8["modules"] if chosen is None else [chosen["modules"]]:
        policy = provision(m)[0]
        for mode, regular, reserve in zip(MODES, (2, 1, 1, 0), (0, 0, 1, 2), strict=True):
            if reserve > m:
                continue
            released, binary, three = arms(policy, inputs, case,
                                          np.full(size, regular), np.full(size, reserve))
            for alarm in (False, True):
                choose = released & (alarm or pressure)
                out[m, mode, alarm] = int(np.where(choose, binary["joint"], three["joint"]).sum())
    return label, out


def aggregate(stage, chosen, execute):
    n, step = PLAN8[stage+"_n"], PLAN8["block"]
    rows = {label: Counter() for label in P6["scenarios"]}
    jobs = ((stage, key, i, min(step, n-start), chosen)
            for key in rows for i, start in enumerate(range(0, n, step)))
    for label, counts in execute(block, jobs):
        rows[label].update(counts)
    return rows


def outage(label):
    return P5["regimes"][P6["scenarios"][label]["regime"]]["backup_outage"]


def surface(cells, p, m, cutoff, field):
    def value(b, r, c, loss):
        alarm = trigger(min(1., max(0., p+b)), cutoff)
        weights = station_mix(p, r, c, loss, m)
        score = sum(weights[i]*((1-alarm)*cells[mode]["off"][field]+alarm*cells[mode]["on"][field])
                    for i, mode in enumerate(MODES) if mode in cells)
        return dict(value=score, bias=b, primary=r, coupling=c, controller=loss)
    return min((value(b, *corner) for b in PLAN7["bias"] for corner in corners(p)),
               key=lambda x: x["value"])


def conditional(row, m, n, alpha=None):
    def cell(k):
        if alpha is None:
            return dict(rate=k/n)
        return dict(successes=k, **bounds(k, n, alpha))
    return {mode: {key: cell(row[m, mode, a]) for a, key in ((False, "off"), (True, "on"))}
            for mode in MODES if (m, mode, False) in row}


def rank(rows):
    scores = []
    for m, q, a in product(PLAN8["modules"], PLAN8["posterior_quantiles"], PLAN8["alarm_thresholds"]):
        cutoff = rule(m, q, a)
        minima = {key: surface(conditional(row, m, PLAN8["screen_n"]), outage(key), m,
                               cutoff, "rate")["value"] for key, row in rows.items()}
        scores.append(dict(modules=m, quantile=q, threshold=a, cutoff=cutoff,
                           minima=minima, worst=min(minima.values())))
    scores.sort(key=lambda s: (-s["worst"], s["modules"], -s["quantile"], s["threshold"]))
    return scores


def select(execute=map):
    files = manifest()
    rows = aggregate("screen", None, execute)
    scores = rank(rows)
    return dict(files=files, selected=scores[0], scores=scores,
                reservations={str(m): provision(m)[1] for m in PLAN8["modules"]},
                screening_counts={k: {"_".join(map(str, key)): v for key, v in row.items()}
                                  for k, row in rows.items()})


def validate(lock, execute=map):
    if manifest() != lock["files"]:
        raise ValueError("phase 8 lock mismatch")
    rows = {}
    for label, counts in lock["screening_counts"].items():
        rows[label] = {(int(m), mode, a == "True"): v for k, v in counts.items()
                       for m, mode, a in [k.split("_")]}
    scores = rank(rows)
    if scores != lock["scores"] or scores[0] != lock["selected"]:
        raise ValueError("selection mismatch")
    chosen = scores[0]
    direct = aggregate("direct", chosen, execute)
    stress = aggregate("stress", chosen, execute)
    m, cutoff = chosen["modules"], chosen["cutoff"]
    alpha = PLAN8["alpha"]/(18*len(direct))
    target = PLAN8["target"]
    results = {}
    for key, row in direct.items():
        measured = dict(row, **bounds(row["joint"], PLAN8["direct_n"], alpha))
        measured["status"] = decision(measured["lower"], measured["upper"], target)
        cells = conditional(stress[key], m, PLAN8["stress_n"], alpha)
        worst = {field: surface(cells, outage(key), m, cutoff, field)
                 for field in ("rate", "lower", "upper")}
        status = decision(worst["lower"]["value"], worst["upper"]["value"], target)
        results[key] = dict(direct=measured, conditional=cells, worst=worst, stress_status=status)
    passed = all(v["direct"]["status"] == "pass" for v in results.values())
    return dict(plan=PLAN8, selected=chosen, alpha=alpha, scenarios=results,
                direct_pass=passed, robust_pass=passed and all(
                    v["stress_status"] == "pass" for v in results.values()))
