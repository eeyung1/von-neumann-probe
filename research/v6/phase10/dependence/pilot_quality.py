"""Replay the earlier Phase 9 pilot with a yield stratum and ordered fingerprints."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import fields, is_dataclass
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from ..audit.pilot import (SEED, N, SCENARIOS, MODES_EXPECTED, P6, P5, PLAN9, LOCK, freeze,
                           Case, arms, observations, provision, sample)

HERE = Path(__file__).resolve().parent
PILOT = HERE/"pilot.json"
CUTOFF = 1.3


def update(digest, name, value):
    """Frame every effective simulator input and ordered outcome by name, type and shape."""
    if is_dataclass(value):
        for field in fields(value):
            update(digest, name+"/"+field.name, getattr(value, field.name))
    elif isinstance(value, (list, tuple)):
        for i, item in enumerate(value):
            update(digest, name+"/"+str(i), item)
    else:
        array = np.ascontiguousarray(value, dtype=value.dtype.newbyteorder("<"))
        digest.update(json.dumps([name, array.dtype.str, array.shape]).encode()+b"\n")
        digest.update(memoryview(array).cast("B"))


def replay(job):
    idx, size = job
    digest = sha256(f"phase9/{SEED}/{idx}/{size}/{CUTOFF}\n".encode())
    mask = np.zeros(size, dtype=np.uint32)
    counts = {}
    for i, label in enumerate(SCENARIOS):
        cfg = P6["scenarios"][label]
        regime = P5["regimes"][cfg["regime"]]
        case = Case(cfg["copy"], cfg["scale"], 1., 2.5)
        data = sample(SEED, idx, size, regime["rho"])
        inputs = observations(data, SEED, idx, case, regime)
        update(digest, label, inputs)
        high = data.gens[5].multiplier >= CUTOFF
        update(digest, label+"/high_loss", high)
        counts[label] = [int(high.sum())]
        for j, (regular, reserve) in enumerate(((2, 0), (1, 0), (1, 1), (0, 2))):
            passed, binary, three = arms(provision(2)[0], inputs, case,
                                         np.full(size, regular), np.full(size, reserve))
            success = np.where(passed, binary["joint"], three["joint"])
            mask |= success.astype(np.uint32) << (4*i+j)
            counts[label].append(int((success & high).sum()))
    update(digest, "outcomes", mask)
    return digest.hexdigest(), counts, Counter(map(int, mask))


def build(workers):
    if (SEED != 60901 or N != 1000000 or PLAN9["block"] != 2500 or
            freeze() != json.loads(LOCK.read_text())):
        raise ValueError("Phase 9 pilot changed")
    ref = json.loads((HERE.parent/"audit/pilot-histogram.json").read_text())
    step = PLAN9["block"]
    hashes, counts = [], Counter()
    totals = {s: np.zeros(5, dtype=np.int64) for s in SCENARIOS}
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for digest, rows, masks in pool.map(replay, [(i, step) for i in range(N//step)]):
            hashes.append(digest)
            counts.update(masks)
            for s in SCENARIOS:
                totals[s] += rows[s]
    if (ref["counts"] != [[m, counts[m]] for m in sorted(counts)]
            or tuple(ref["scenarios"]) != SCENARIOS or tuple(ref["modes"]) != MODES_EXPECTED):
        raise ValueError("paired pilot mismatch")
    high = {s: dict(zip(("n", *MODES_EXPECTED), v.tolist(), strict=True)) for s, v in totals.items()}
    return dict(seed=SEED, n=N, block=step, cutoff=CUTOFF, high_loss=high, sha256=hashes)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = build(args.workers)
    if args.check:
        if result != json.loads(PILOT.read_text()):
            raise ValueError("pilot fingerprints or counts changed")
        print("PASS  Phase 9 ordered pilot replay and yield groups.")
    else:
        print(json.dumps(result, indent=2))
