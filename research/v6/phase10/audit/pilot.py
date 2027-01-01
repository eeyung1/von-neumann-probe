"""Rebuild the joint 20-bit histogram from Phase 9 only, using paired mission rows."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[3]))
from simulator.v6.phase9.study import (LOCK, PLAN9, P6, P5, MODES, Case, arms, freeze,
                                      observations, provision, sample)

SEED = 60901
N = 1_000_000
SCENARIOS = ("nominal", "degraded", "severe", "common", "expensive")
MODES_EXPECTED = ("two", "one", "mixed", "island")


def block(job):
    idx, size = job
    mask = np.zeros(size, dtype=np.uint32)
    for i, label in enumerate(SCENARIOS):
        cfg = P6["scenarios"][label]
        regime = P5["regimes"][cfg["regime"]]
        case = Case(cfg["copy"], cfg["scale"], 1., 2.5)
        data = sample(SEED, idx, size, regime["rho"])
        inputs = observations(data, SEED, idx, case, regime)
        for j, (regular, reserve) in enumerate(((2, 0), (1, 0), (1, 1), (0, 2))):
            released, binary, three = arms(provision(2)[0], inputs, case,
                                            np.full(size, regular), np.full(size, reserve))
            success = np.where(released, binary["joint"], three["joint"])
            mask |= success.astype(np.uint32) << (4*i+j)
    return Counter(map(int, mask))


def build(workers):
    if (freeze() != json.loads(LOCK.read_text()) or MODES != MODES_EXPECTED
            or PLAN9["stress_seed"] != SEED or PLAN9["n"] != N):
        raise ValueError("Phase 9 inputs changed")
    step = PLAN9["block"]
    jobs = ((idx, min(step, N-start)) for idx, start in enumerate(range(0, N, step)))
    counts = Counter()
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for row in pool.map(block, jobs):
            counts.update(row)
    prior = json.loads((HERE.parents[1]/"phase9/results.json").read_text())
    if sum(counts.values()) != N:
        raise ValueError("missing pilot rows")
    for i, label in enumerate(SCENARIOS):
        for j, mode in enumerate(MODES):
            total = sum(n for mask, n in counts.items() if mask & (1 << (4*i+j)))
            if total != prior["scenarios"][label]["conditional"][mode]["successes"]:
                raise ValueError(f"pilot mismatch: {label}/{mode}")
    return dict(seed=SEED, n=N, scenarios=SCENARIOS, modes=MODES, block=step,
                counts=[[mask, counts[mask]] for mask in sorted(counts)])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=4)
    print(json.dumps(build(parser.parse_args().workers), sort_keys=True))
