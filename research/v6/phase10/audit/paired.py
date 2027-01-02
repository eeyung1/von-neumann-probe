"""Audit conditional coverage and plug-in joint power with paired Phase 9 rows."""
import json
from pathlib import Path

import numpy as np
from scipy.special import betaincinv
from scipy.stats import binom

from .polytope import DESIGN, MODES, OUTAGES, weights

HERE = Path(__file__).resolve().parent
N, REPS, SEED = 2_000_000, 100_000, 61004
TAIL = .05/40


def load_pilot(record):
    if (record["n"], record["seed"], record["block"], tuple(record["scenarios"]),
        tuple(record["modes"])) != (1_000_000, 60901, 2500, tuple(OUTAGES), MODES):
        raise ValueError("wrong pilot metadata")
    pairs = record["counts"]
    if not pairs or any(type(v) is not int or type(c) is not int or
                        not 0 <= v < 2**20 or not 0 < c <= record["n"] for v, c in pairs):
        raise ValueError("invalid pilot cells")
    mask, freq = np.array(pairs, dtype=np.int64).T
    if not np.all(np.diff(mask) > 0) or freq.sum() != record["n"]:
        raise ValueError("pilot count total or ordering")
    bits = (mask[:, None] >> np.arange(20)) & 1
    data = json.loads((HERE.parents[1]/"phase9/results.json").read_text())
    expected = [data["scenarios"][s]["conditional"][m]["successes"] for s in OUTAGES for m in MODES]
    if not np.array_equal(freq @ bits, expected):
        raise ValueError("paired pilot does not reproduce all 20 Phase 9 counts")
    return freq/record["n"], bits, np.array(expected)/record["n"]


def lower(k):
    return np.where(k == 0, 0., betaincinv(np.maximum(1, k), N-k+1, TAIL))


def minima(values):
    """Each row is one set of 20 conditional probabilities."""
    return np.column_stack([
        (values[:, i*4:i*4+4] @ np.asarray(weights(p, *DESIGN), dtype=float).T).min(axis=1)
        for i, p in enumerate(OUTAGES.values())])


def conservative(prob):
    k = binom.ppf(.005, N, prob).astype(np.int64)
    floor = float(minima(lower(k)[None, :]).min())
    failure = float(binom.cdf(k-1, N, prob).sum())
    return dict(minimum=floor, joint_lower=max(0., 1-failure) if floor >= .95 else 0.)


def paired_bracket(bits, prob):
    """Bound joint pass probability under the retrieved pilot distribution only."""
    if not np.all(bits[:, -4:] == bits[:, -1:]):
        raise ValueError("expensive outcomes differ within a paired row")
    # Only here, the empirical expensive-transfer count is identical for all modes.
    factor = float(minima(np.ones((1, 20)))[0, -1])
    low, high = 0, N
    while high-low > 1:
        mid = (low+high)//2
        if lower(mid)*factor >= .95:
            high = mid
        else:
            low = mid
    if not lower(low)*factor < .95 <= lower(high)*factor:
        raise ValueError("no count crossing")
    upper = float(binom.sf(high-1, N, prob[-1]))
    # A separate sufficient pass event for the other four scenarios.
    k = binom.ppf(1e-8, N, prob).astype(np.int64)
    floor = float(minima(lower(k)[None, :])[0, :-1].min())
    if floor < .95:
        raise ValueError("other scenario thresholds are insufficient")
    shortfall = float(binom.cdf(k[:-4]-1, N, prob[:-4]).sum())
    return dict(expensive_threshold=high, factor=factor, other_floor=floor,
                other_shortfall_bound=shortfall, lower=max(0., upper-shortfall), upper=upper)


def summarize(hits, n):
    # Marginal 95% Monte Carlo interval for one event in the resampling study.
    k = int(hits)
    return dict(hits=k, fraction=k/n,
                lo=float(betaincinv(k, n-k+1, .025)) if k else 0.,
                hi=float(betaincinv(k+1, n-k, .975)) if k < n else 1.)


def run(reps=REPS):
    record = json.loads((HERE/"pilot-histogram.json").read_text())
    freq, bits, prob = load_pilot(record)
    rng = np.random.Generator(np.random.PCG64(SEED))
    hits = np.zeros(5, dtype=np.int64)
    joint = covered = 0
    for start in range(0, reps, 2000):
        counts = rng.multinomial(N, freq, size=min(2000, reps-start)) @ bits
        # Evaluate each distinct binomial count only once per batch.
        k, index = np.unique(counts.ravel(), return_inverse=True)
        lo = lower(k)[index].reshape(counts.shape)
        hi = 1-lower(N-k)[index].reshape(counts.shape)
        covered += int(((lo <= prob) & (prob <= hi)).all(axis=1).sum())
        passed = minima(lo) >= .95
        joint += int(passed.all(axis=1).sum())
        hits += passed.sum(axis=0)
    return dict(synthetic=True, plugin="Phase 9 paired empirical distribution",
                seed=SEED, n=N, reps=reps, masks=len(freq), design=list(DESIGN),
                conservative=conservative(prob), paired_bracket=paired_bracket(bits, prob),
                all_20_covered=summarize(covered, reps),
                joint_pass=summarize(joint, reps),
                scenarios={s: summarize(k, reps) for s, k in zip(OUTAGES, hits, strict=True)})


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, allow_nan=False))
