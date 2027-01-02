# Phase 20 · How much early protection must work?

**The production-only design passed all 210 cases on fresh draws.** The lowest simultaneous lower bound was **95.229573%**. The design gives no credit for local controllers bypassing shared clearance failures. The main uncertainty is how much loss reduction the same prevention budget can actually deliver in the first four generations.

[Protocol committed before sampling](https://github.com/eeyung1/von-neumann-probe/tree/e9ad0d758bfc21c620e7e339f7d65a7194653072/research/v6/phase20) · [Input hashes](lock.json) · [Counts and digests](counts.json) · [All results](grid.csv) · [Additional restart stress](recovery.csv) · [Audit](audit.py)

## Confirmation

The mission requires at least 50 conforming G6 probes within 14,400 hours and zero defective releases. The following rows combine the strongest clearance and workshop settings in the [Phase 18 grid](../phase18/plan.json). Degraded conditions with both combined stresses gave the lowest bound of all 210 primary results.

| Scenario | Joint estimate | Simultaneous lower | Simultaneous upper | Additional restart stress lower |
|---|---:|---:|---:|---:|
| Nominal | 95.7597% | 95.7020% | 95.8169% | 95.6858% |
| Degraded | 95.2875% | 95.2296% | 95.3449% | 95.2115% |
| Severe | 96.2767% | 96.2261% | 96.3267% | 96.2119% |
| Common | 96.1541% | 96.1026% | 96.2051% | 96.0879% |
| Expensive transfers | 95.7078% | 95.6528% | 95.7621% | 95.6367% |

The combined workshop model uses marginal shock probability 0.002 at each boundary, lag-one correlation 0.5, 90% recovery and a 20-hour delay on 25% of successful resets. Combined clearance uses common loss 0.05, overlap weight 0.10 and additional start failure 0.02. The emergency modules retain their existing command risk.

We applied the [Phase 19 redistribution](../phase19/METHOD.md) without local arming. Raising G1–G4 planned yields to 99.95% takes 59.3595 prevention units from G6 under binary branching or 66.2672 under the three-child continuation. Total effort stays at 183.88343 units. Nominal G6 yield falls from 99.4430% to 98.5918% or 98.3494%, respectively. The founder remains at 100 kg including 50 g of isolation. Activation and restart share 66.54 kWh. Each emergency module can draw 260 of its allocated 300 kWh.

## What if the early gains fall short?

The response fraction measures the share of additional **log loss reduction** realized at each early slot. For example, G4 originally loses 0.5% of builds before random multipliers. The design targets 0.05%. At half response the geometric midpoint is about 0.1581% loss. All rows pay the full terminal cost, including the zero-response case.

| Response | Pass | Inconclusive | Below | Lowest lower bound | Lowest with additional restart stress |
|---|---:|---:|---:|---:|---:|
| 100% | 210 | 0 | 0 | 95.2296% | 95.2115% |
| 87.5% | 210 | 0 | 0 | 95.1902% | 95.1720% |
| 75% | 210 | 0 | 0 | 95.1439% | 95.1255% |
| 62.5% | 210 | 0 | 0 | 95.0855% | 95.0669% |
| 50% | 210 | 0 | 0 | 95.0137% | 94.9948% |
| 25% | 200 | 8 | 2 | 94.8123% | 94.7926% |
| 0% | 149 | 24 | 37 | 94.4605% | 94.4394% |

Half response was the lowest tested level to clear the prespecified grid. At quarter response two degraded cases were below target even at their upper bounds, both with combined clearance and either paired or combined workshop shocks. The grid does not identify a continuous cutoff. Changes in topology can change which missions succeed.

## Additional restart stress

The [secondary calculation](recovery.py) allows the reset outcome to depend on potential mission success. It keeps the conditional shares of fast, slow and failed resets at each single-shock boundary. For each duration, let p be its assigned probability and L the lower bound for success if every mission at that boundary got that duration. At least max(0, p + L − 1) of missions must both receive that duration and succeed. Add the two disjoint contributions, weight by the probability of the single shock at that boundary and include the no-shock contribution. Multiple shocks and failed resets contribute zero. Each duration can use its own worst clearance distribution.

This calculation uses the same simultaneous intervals. It is conservative and separate from the frozen decision. Half response clears 209 of 210 lower bounds here. The remaining 94.9948% bound cannot establish a shortfall by itself. **62.5%** is the lowest tested response clearing all 210 under this additional check. Shock timing remains independent of underlying mission quality, and the potential clearance states still follow the modeled outage constraints.

## Reproduction

Seed 62001 produced two million potential missions per scenario. The scenarios, response levels, durations and service modes share draws. The 10 million scenario evaluations cannot be pooled as independent trials. Exact binomial tails use 0.05/3080 across the whole family. The [runner](study.py) integrates 32 shock histories and minimizes over polytope vertices. The audit checks all 1,470 rows with separate beta quantiles, closed-form weights and 4,410 linear programs. For example, the degraded full-response no-shock counts are 1,919,489 / 1,903,690 / 1,919,489 / 1,919,489 in two, one, mixed and island order. The other ten conditional rows are needed for the reported mission bounds.

From the repository root use Python 3.12 and [pinned dependencies](../requirements.txt).

```sh
python3 -B -m unittest tests.v6.test_phase20 tests.v6.test_phase20_evidence
python3 -B -m research.v6.phase20.audit
OPENBLAS_NUM_THREADS=1 python3 -B -m research.v6.phase20.study check --workers 8
```

The primary runs the unchanged Phase 19 production path. The [response simulator](../../../simulator/v6/phase20/response.py) reuses each primary result only if no potential early build can change in either schedule. A separate test reruns every row on a test stream using direct loss thresholds. The replay checks counts and ordered outcome digests. They cover the sequence of outcomes. The underlying random draws are regenerated from the seed.

## Review decision

Keep the PR in draft. Measure slot-level losses under the original and redistributed budgets, including G6, on separate batches and sites. Check that early gains and terminal penalties occur together. Record timing and failed resets on affected missions. The common response fraction is an assumption, and different slots could respond differently. The [physical review brief](../phase18/PHYSICAL-REVIEW.md) still requires evidence on isolation, power, hardware mass, recovery, extraction and workshop availability. The simulation assumes equipped sites. It cannot establish autonomous replication.
