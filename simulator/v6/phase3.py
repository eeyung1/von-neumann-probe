"""Reproduce Phase 3 with distinct optimization, checking and crossover draws."""
import argparse
from collections import Counter
from itertools import product
import json

from benchmarks.__main__ import compare
from .crossover import crossover, discordant
from .design import PLAN, ROOT
from .lineage import P3, PHASE, Policy, policies, run_policy, sample
from .phase2 import interval


def select(train, choices, n):
    """Exact minimization on the declared finite policy set."""
    risks = {}
    for p in choices:
        rows = [v[p.name] for v in train.values()]
        risks[p.name] = dict(
            failures=max(n-c["joint"] for c in rows),
            repeats=max(c["repeated"] for c in rows),
            weighted=max(n-c["joint"] + P3["repeat_penalty"]*c["repeated"] for c in rows))

    def best(field):
        return min(choices, key=lambda p: (risks[p.name][field], p.hardware.debit, p.name))

    points = {k: (v["failures"], v["repeats"]) for k, v in risks.items()}
    frontier = sorted(k for k, (f, r) in points.items() if not any(
        x <= f and y <= r and (x, y) != (f, r) for x, y in points.values()))
    return best("failures"), best("weighted"), risks, frontier


def experiments(seed, n, choices, compare_pair=None, controls_enabled=False):
    size = P3["block"]
    scenarios = list(product(P3["persistence"], P3["scales"]))
    scores, contrasts, controls = {}, {}, {}
    alpha = P3["alpha"]/(4*2*len(scenarios))
    for rho, scale in scenarios:
        label = f"rho{rho:g}_scale{scale:g}"
        totals = {p.name: Counter() for p in choices}
        pairs = {"joint": Counter(), "repeated": Counter()}
        extra = {}
        for block, start in enumerate(range(0, n, size)):
            data = sample(seed, block, min(size, n-start), rho)
            outcomes = {}
            for p in choices:
                a, b, counts = run_policy(p, data, scale, P3["inheritance"])
                outcomes[p] = (a, b)
                totals[p.name].update(counts)
            if compare_pair:
                new, old = compare_pair
                for k, a, b in zip(pairs, outcomes[new], outcomes[old], strict=True):
                    pairs[k].update(discordant(a, b))
                if controls_enabled and rho == .9:
                    for mode, h in (("parallel", .5), ("strict", .5), ("carry", 0),
                                    ("carry", .5), ("carry", 1)):
                        _, _, counts = run_policy(Policy(mode, "AB"), data, scale, h)
                        key = f"{mode}_inherit{h:g}"
                        extra.setdefault(key, Counter()).update(counts)
        scores[label] = {k: dict(v) for k, v in totals.items()}
        if compare_pair:
            contrasts[label] = {k: interval(c, n, alpha) for k, c in pairs.items()}
            if extra:
                if len({c["joint"] for k, c in extra.items() if k.startswith("carry")}) != 1:
                    raise RuntimeError("inheritance changed first failure")
                controls[label] = {k: dict(c) for k, c in extra.items()}
    return scores, contrasts, controls


def run():
    seeds = [P3["train_seed"], P3["check_seed"], P3["crossing_seed"], P3["bank_seed"],
             PHASE["seed"], PLAN["training_seed"], PLAN["check_seed"]]
    if len(set(seeds)) != len(seeds):
        raise ValueError("each stage requires a fresh seed")
    if min(P3[k] for k in ("train_n", "check_n", "crossing_n", "block")) < 1:
        raise ValueError("invalid sample size")
    choices = policies()
    train, _, _ = experiments(P3["train_seed"], P3["train_n"], choices)
    old, new, risks, frontier = select(train, choices, P3["train_n"])
    check, paired, controls = experiments(P3["check_seed"], P3["check_n"],
                                          list(dict.fromkeys((new, old))), (new, old), True)
    banks = (Policy("carry", "ABC"), Policy("carry", "AB"))
    bank_check, bank_pairs, _ = experiments(P3["bank_seed"], P3["check_n"], banks, banks)
    return dict(plan=P3, pilot=PLAN, routing=PHASE, training=train,
                training_risks=risks, frontier=frontier, joint_only=old.name,
                weighted=new.name, check=check, paired=paired,
                controls=controls, crossover=crossover(),
                bank_check=bank_check, bank_pairs=bank_pairs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="verify phase3.json")
    args = parser.parse_args()
    data = run()
    if args.check:
        compare(data, json.loads((ROOT / "phase3.json").read_text()))
        print("PASS  V6 phase 3 reproduced.")
    else:
        print(json.dumps(data, sort_keys=True, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
