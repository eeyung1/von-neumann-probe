"""Paired sensitivity study of persistent faults and G3 reassignment costs."""
import argparse
from collections import Counter
from itertools import product
import json

import numpy as np

from benchmarks.__main__ import compare
from simulator.v5.estimates import paired
from .design import Design, PLAN, ROOT
from .mission import draw, evaluate, gates
from .routing import PHASE, Routing


def candidates():
    def make(topology="three", diverse=True, setup=0):
        d = Design(topology, PHASE["voters"], diverse, PHASE["reserve"], setup)
        d.validate()
        return d
    yield "binary", make("binary"), None
    yield "pilot_AA", make(diverse=False), None
    yield "pilot_AB", make(), None
    yield "fixed", make(), "fixed"
    for setup, scale in product(PHASE["setup_effort"], PHASE["transfer_scale"]):
        yield f"setup{setup:g}_scale{scale:g}", make(setup=setup), scale


def exposure(gens):
    reference = np.stack([g.reference for g in gens], axis=1)
    both = reference.all(axis=2)
    power = np.stack([g.power for g in gens], axis=1)
    return dict(reference_faults=int(reference.sum()),
                both_faults=int(both.sum()),
                both_at_risk=int(both[:, :-1].sum()),
                both_adjacent=int((both[:, :-1] & both[:, 1:]).sum()),
                power_cuts=int(power.sum()),
                missions_with_cut=int(power.any(axis=1).sum()))


def record(pairs, key, a, b):
    pairs[key].update(wins=int(np.count_nonzero(a & ~b)),
                      losses=int(np.count_nonzero(b & ~a)))


def interval(counts, n, alpha):
    w, l = counts["wins"], counts["losses"]
    low = paired(w, l, n, alpha)
    high = paired(l, w, n, alpha)
    return dict(wins=w, losses=l, difference=low["difference"],
                lower=low["lower_difference"], upper=-high["lower_difference"])


def run():
    n, block_size, seed = PHASE["missions"], PHASE["block"], PHASE["seed"]
    if n < 1 or block_size < 1 or seed in (PLAN["training_seed"], PLAN["check_seed"]):
        raise ValueError("phase 2 requires a fresh sample")
    choices = list(candidates())
    priced = [name for name, _, mode in choices if mode not in (None, "fixed")]
    contrasts = [(name, control) for name in priced for control in ("fixed", "binary")]
    contrasts.append(("pilot_AB", "pilot_AA"))
    envs = PHASE["environments"]
    if envs.get("fresh") != ["all", 0]:
        raise ValueError("missing fresh baseline")
    comparisons = len(contrasts)*len(envs) + len(envs)-1
    alpha = PHASE["family_alpha"] / (4*comparisons)
    report = {}
    baseline = []
    for env in ["fresh", *(key for key in envs if key != "fresh")]:
        scope, rho = envs[env]
        totals = {name: Counter() for name, _, _ in choices}
        hazards = Counter()
        pairs = {f"{a}_vs_{b}": Counter() for a, b in contrasts}
        if env != "fresh":
            pairs["pilot_AB_vs_fresh"] = Counter()
        for block, start in enumerate(range(0, n, block_size)):
            size = min(block_size, n-start)
            gens = draw(seed, block, size, "shared", rho=rho, scope=scope)
            hazards.update(exposure(gens))
            rng = np.random.default_rng([seed, block, 1])
            delay = rng.uniform(0, PHASE["handoff_max_h"], (size, 8))
            banks = {ab: [gates(g, PHASE["voters"], ab) for g in gens]
                     for ab in (False, True)}
            outcomes = {}
            for name, d, mode in choices:
                route = None
                if mode is not None:
                    route = Routing(None if mode == "fixed" else mode, delay)
                outcomes[name], counts = evaluate(d, gens, banks[d.diverse],
                                                  route=route, diagnostics=True)
                totals[name].update(counts)
            for a, b in contrasts:
                record(pairs, f"{a}_vs_{b}", outcomes[a], outcomes[b])
            if env == "fresh":
                baseline.append(outcomes["pilot_AB"])
            else:
                record(pairs, "pilot_AB_vs_fresh", outcomes["pilot_AB"], baseline[block])
        keep = ("joint", "short", "bad", "repeated_bad", "power", "orphaned",
                "redirected", "capacity_denied", "time_denied", "resource_denied",
                "transfer_kg", "transfer_kwh", "transfer_h")
        cells = {k: {field: c[field] for field in keep if field in c} for k, c in totals.items()}
        for name in priced:
            c = cells[name]
            if c["orphaned"] != sum(c[k] for k in ("redirected", "capacity_denied",
                                                    "time_denied", "resource_denied")):
                raise RuntimeError("unbalanced transfer counts")
        report[env] = dict(hazards=dict(hazards), cells=cells,
                           contrasts={k: interval(c, n, alpha) for k, c in pairs.items()})
    return dict(plan=PHASE, pilot_inputs=PLAN, tail_alpha=alpha, environments=report)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="verify phase2.json")
    args = parser.parse_args()
    data = run()
    if args.check:
        compare(data, json.loads((ROOT / "phase2.json").read_text()))
        print("PASS  V6 phase 2 reproduced.")
    else:
        print(json.dumps(data, sort_keys=True, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
