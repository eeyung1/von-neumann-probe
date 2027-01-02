"""Screen four fixed protection prefixes on paired no-shock production."""
import json
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from simulator.v6.phase11.study import inputs_for, draws
from simulator.v6.phase19.engine import evaluate, MODES, RESERVES
from research.v6.phase18.sample import LABELS

SEED = 61901
N = 50000


def block(job):
    s, i = job
    n = 2500
    inputs, case = inputs_for(SEED, s, i, n)
    events = draws(SEED, i, n)
    u = np.random.default_rng([SEED, i, 14]).random((2, n, RESERVES))
    carrier = "both" if s == "expensive" else "original"
    rows = []
    for through in (0, 2, 3, 4):
        _, x, _ = next(evaluate(inputs, case, events, u, np.ones(n), carrier, (through, True), (0,)))
        rows.append([int(x[m].sum()) for m in MODES])
    return np.array(rows)


def run(execute):
    jobs = [(s, i) for s in LABELS for i in range(N//2500)]
    rows = np.array(list(execute(block, jobs))).reshape(len(LABELS), -1, 4, 4).sum(axis=1)
    # Fixed tie break toward the less expensive prefix.
    scores = rows[:, :, 0].min(axis=0)
    return dict(seed=SEED, n=N, counts=dict(zip(LABELS, rows.tolist(), strict=True)),
                prefix=(0, 2, 3, 4)[int(scores.argmax())])


if __name__ == "__main__":
    with ProcessPoolExecutor(6) as pool:
        print(json.dumps(run(pool.map), indent=2))
