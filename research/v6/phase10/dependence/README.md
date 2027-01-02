# When do emergency starts fail?

**The Phase 10 result is sensitive to which missions lose emergency capacity.** All five scenarios still pass if the two modules can fail together but each retains 97.7% availability in every regular outage state when the emergency controller is up. If startup failures can concentrate during regular outages, only the nominal scenario passes at the worst allowed allocation. This is a sensitivity test of the [original result](../README.md). It does not estimate the frequency of that allocation in hardware.

[Results](results.json) · [Linear program](model.py) · [Calculation](report.py) · [Pilot data](pilot.json) · [Tests](../../../../tests/v6/test_phase10_dependence.py)

## 1. Emergency start dependence on archived Phase 10 counts

The three columns use the same Phase 10 conditional lower bounds. The **pair** test varies dependence between the two module starts while keeping both marginal start probabilities fixed in each regular outage state. The **concentration** test instead keeps the overall frequencies of zero, one and two starts fixed given controller survival, but permits any association with regular outages. These are separate tests. They are not ordered by inclusion.

| Scenario | Original lower bound | Pair lower bound | Concentration lower bound | Largest adverse fraction passing |
|---|---:|---:|---:|---:|
| Nominal | 95.345865% | 95.345521% | 95.345467% | 100% |
| Degraded | 95.165506% | 95.162179% | 93.373203% | 9.2347% |
| Severe | 96.170892% | 96.162892% | 94.359715% | 64.6511% |
| Common failures | 96.047926% | 96.039982% | 94.239067% | 57.9356% |
| Expensive transfers | 95.090444% | 95.089452% | 93.300023% | 5.0516% |

At maximum concentration all four non-nominal upper bounds also fall below 95%. At a 10% adverse fraction, degraded and expensive transfers are inconclusive. An adverse fraction of 10% mixes 90% of the original start law with 10% of the worst allowed assignment, keeping the same underlying outage law. It is neither an outage rate nor the Phase 10 dependence weight λ.

### Why expensive transfers bind

With both regular stations down, the fleet needs two emergency starts. Other service configurations with sufficient capacity had identical conditional bounds in this scenario. Write L = 0.952041054896 for the common conditional lower bound. At the adverse regular-outage vertex, 2% of missions lose both regular stations. The probability of this double outage with a live emergency controller is

```text
B = (1−0.01) × 0.02 × (1−0.01) + 0.01 × (0.02−0.01) = 0.019702.
```

This vertex minimizes success because outside double outages the conditional bound is constant, and increasing joint regular loss increases the probability of insufficient capacity. With t = 0.977, the available mass of live-controller missions with fewer than two starts is 0.99 × (1−t²) = 0.04501629. This exceeds B. At full concentration the model can therefore put a failed start on every double outage with a live controller. At adverse fraction f the lower bound is

```text
L × [0.98 + (1−f) × B × t²].
```

It reaches 95% at f ≈ 0.050516. Along this path the probability of at least one failed start given a double outage and a live controller rises from **4.5471% to 9.3690%**. The estimate crosses at f ≈ 0.07594 and the upper endpoint at f ≈ 0.10118. This is a model-specific diagnostic, not a measured tolerance.

## 2. Build quality in the Phase 9 pilot

The Phase 10 archive contains no row-level quality labels. We therefore replayed only the earlier Phase 9 pilot (seed 60901, one million potential missions per scenario). We split each row by its pre-build G6 yield-loss multiplier. A value of at least 1.3 defines the high-loss group. The [generator](../../../../simulator/v6/mission.py) maps a standard normal marginal through its CDF to a uniform multiplier on [0.5, 1.5], so the group weight under the model is 20%. This is a proxy for yield conditions. It includes no measured hardware quality or feedback from the subsequent service outcome.

| Scenario | Stratified baseline | Quality and outages | Quality, outages and startup concentration |
|---|---:|---:|---:|
| Nominal | 95.269222% | 95.269221% | 95.268820% |
| Degraded | 95.092525% | 95.091684% | 93.287556% |
| Severe | 96.110542% | 96.109826% | 94.291287% |
| Common failures | 95.980564% | 95.979817% | 94.163363% |
| Expensive transfers | 95.006062% | 95.005487% | 93.207591% |

These are exploratory simultaneous lower bounds for the pilot only. We condition on group sizes, form exact binomial intervals for five scenarios × two groups × four service states at 0.05/80 per tail, and apply nonnegative weights. The Phase 10 and pilot tables are separate families. They have different samples and interval widths. Neither is evidence of physical calibration.

The quality-only case allows high-loss missions to coincide with any regular or controller outage, with starts still independent and identically distributed given controller survival. Its small change here does not rule out more detailed dependence. The joint case also permits starts to depend on the quality group. Assignments minimize mission success, so losses can move to otherwise successful missions. This is an adverse bound, not a causal assertion that low yield induces outages.

## 3. Constraints and checks

Retain the [eight-state model](../audit/README.md) with d = 0.01, λ = 0.01 and additive path failure q = 0.003. For each feasible dependent distribution π over primary, backup and controller outages, the realized outage probability for a cell is λ times its π mass plus (1−λ) times its regular-pair mass times the independent controller probability. Retain Phase 10's bound on primary outage and its regular dependence range.

The linear program splits each realized cell across two quality groups and the number K of available emergency modules. A shutdown fixes K = 0. Otherwise K can be 0, 1 or 2. Each singleton start is symmetric between the two modules. Count potential starts even when no module is needed. Two regular stations ignore K. One regular station needs K ≥ 1 for mixed service. With no regular station only K = 2 can succeed.

- **baseline** uses independent quality and a Binomial(2,t) start count in every cell with a live controller.
- **quality** preserves the start law in each cell but frees the assignment of quality groups while retaining their marginal weights.
- **pair** allows any start count distribution with mean 2t per surviving cell and independent quality.
- **relocation** preserves the full Binomial(2,t) law only after averaging over surviving cells, with independent quality.
- **joint** additionally frees quality assignment, keeping both the quality marginal and the overall start count distribution.
- **unrestricted** retains the quality marginal and only the overall mean 2t given controller survival. It still respects the original outage constraints.

Within each group and service mode the conditional mission probabilities remain fixed. This assumption excludes finer dependence on build histories. The LP minimizes each surface independently. At every feasible π the independent assignment remains available, so the minimum cannot increase as the adverse fraction grows. The report uses bisection for threshold crossings. Tests check feasible marginals, nested cases, the closed form above and all 15 original estimates and endpoints.

## 4. Evidence and reproducibility

From the repository root with Python 3.12 and [pinned dependencies](../../requirements.txt), run

```sh
python3 -B -m research.v6.phase10.dependence.report --check
python3 -B -m unittest tests.v6.test_phase10_dependence
```

The optional command below replays the **Phase 9 pilot only**. It checks all 400 ordered block fingerprints, quality-group counts and the [paired pilot histogram](../audit/pilot-histogram.json).

```sh
OPENBLAS_NUM_THREADS=1 python3 -B -m research.v6.phase10.dependence.pilot_quality --check --workers 4
```

[The recorder](pilot_quality.py) hashes the seed, block index, size and cutoff, then the effective simulator input arrays by scenario, the group flags and the ordered 20-bit outcome masks. Arrays carry their names, shapes and little-endian dtypes. Exact floating-point fingerprints may depend on platform and math libraries. These fingerprints were created during this new pilot replay. They cannot authenticate the historical Phase 10 sequence. A replay of that experiment could compare counts, but the original run lacks the block records needed to verify its order.

## What to measure before a hardware claim

Record both modules' potential starts during double regular outages with a surviving controller. Record comparable control trials, the yield conditions and the shared supply or control faults. Compare the conditional failed-start frequency with the overall one. Log unavailable and untested paths separately. A real design also needs a measured mass ledger for both packs and isolation equipment, startup energy and timing under load, and independent review. The 50 g reservation is still an assumption.
