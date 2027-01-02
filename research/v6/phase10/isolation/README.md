# Can isolated emergency starts preserve the Phase 10 result?

**Yes in the model, provided each module is ready by hour six with probability at least 97.7% in every relevant outage state with a live controller.** All five lower bounds clear 95% under this assumption, even with arbitrary dependence between the two starts. No retry benefit is needed. The proposed hardware has no measured mass, timing or conditional reliability data yet.

[Shared-source outage limits and modular power](SHARED.md) · [Central supply and storage audit](SUPPLY.md) · [Component ledger, checkpoint timing and common-fault limits](ENGINEERING.md) · [Calculation](check.py) · [Results](results.json) · [Regression tests](../../../../tests/v6/test_phase10_isolation.py) · [Earlier dependence tests](../dependence/README.md) · [Frozen evidence](../README.md)

## What the isolation has to achieve

Keep the [two 0.65 kg modules](../../phase8/plan.json) and their separate packs. Reserve the remaining **50 g total** for one local contactor and optical control interface on each path, including drivers, wiring, mounting and insulation. An equal split allows 25 g per path. Verify the assembled mass, absence of a shared bus or ground with the regular stations, and possible common failures through commands, resets, power, thermal conditions and manufacturing. This allocation is a design target. It supplies no numerical probability of a shared fault.

Let t be the conditional availability of each path given the regular outage state and a surviving emergency controller. If both marginals equal 0.977, the probability of **at least one** missed start is between 2.3% and 4.6%. Conditional independence gives 1 − t² = 4.5471%. Even a joint probability of zero simultaneous misses is possible when the failures are disjoint. With marginals at least t, only the upper limit of 4.6% is needed.

The earlier **5.0516%** threshold is a mixture weight that moves failures preferentially into outages. On that particular mixture path it corresponds to a **9.3690%** chance of at least one missed start during double outages with a live controller. Comparing 4.5471% directly with 5.0516% cannot establish the mixture weight. Measuring the conditional start rates tests the proposed constraint directly.

## Results from existing counts

| Scenario | Pair lower bound | Minimum common t for 95% | Split-budget lower bound | Separate pilot with yield dependence |
|---|---:|---:|---:|---:|
| Nominal | 95.345521% | 0% | 95.342479% | 95.268876% |
| Degraded | 95.162179% | 93.496597% | 95.159120% | 95.088320% |
| Severe | 96.162892% | 69.375105% | 96.160161% | 96.101345% |
| Common failures | 96.039982% | 72.323756% | 96.037208% | 95.971321% |
| Expensive transfers | **95.089452%** | **95.315519%** | **95.086370%** | **95.004491%** |

The first three columns use archived Phase 10 counts. The first two retain the original simultaneous bounds. The third reserves half the error budget for the proposed measurements below. The nominal backup never fails and the one-station result suffices there. The minimum t values are model sensitivities under the original error budget.

With one regular station available, the worst case puts the two failures together. At least one module starts with probability at least t. With neither regular station available, disjoint failures minimize the probability of two starts to max(0, 2t − 1). These two sharp bounds may be attained in different states. We apply them before minimizing over the [outage vertices](../audit/polytope.py), keeping shutdown probability d = 0.01 and dependence weight λ = 0.01. The resulting bounds match the earlier pair linear program.

For expensive transfers the binding vertex gives 0.019702 probability of a double outage with a live controller. The lower bound is 0.952041054896 × [0.98 + 0.019702 × max(0, 2t − 1)]. Setting this to 0.95 gives the threshold in the table. The calculation assumes conditional service outcomes remain representative after assigning outages and starts.

The last column relaxes that assumption using the [Phase 9 pilot](../dependence/pilot.json). A linear program permits arbitrary association of the two yield groups with outages and starts, with 20% high-loss mass overall and mean 1.954 starts in each live state. Module labels are interchangeable for service, so singleton starts can be assigned symmetrically. The pilot uses its own 0.05/80 tails. Its smallest margin is **0.004491 percentage points**. This exploratory result cannot exclude selection within a yield group or substitute for measured performance.

## Time and energy

At maximum service each module uses 6 h × 10 kW plus 16 × 2.5 h × 5 kW. That leaves 40 kWh in its 300 kWh reservation. Local storage is a separate design assumption. The 66.54 kWh unallocated elsewhere in the system is outside those reservations.

| Schedule | Latest ready | Startup peak only | Heaviest pack draw | Fits six hours and pack? |
|---|---:|---:|---:|---|
| Parallel | 6 h | 20 kW | 260 kWh | Yes |
| Serial full starts | 12 h | 10 kW | 260 kWh | No |
| One full failed start then retry, other path in parallel | 12 h | 20 kW | 320 kWh | No |

Two full starts need 120 kWh within six hours, so the average startup power alone must reach 20 kW. Even a short extra delay before an unchanged six-hour sequence misses the deadline. A control-only retry could fit **inside** that sequence if measured detection, reset and remaining startup times sum to at most six hours and extra energy stays within 40 kWh per pack. Check concurrent loads and transient peaks, and measure recovery conditional on the first failure. Persistent faults can defeat both attempts. Count readiness once per module per demand.

## Proposed qualification test, unexecuted

1. Freeze the build, environmental distribution, live-controller definition and readiness criteria before testing. Inject primary-only loss in nominal and primary-only, backup-only and double loss in each other scenario. Record controller losses separately to check d and λ. Do not discard path failures.
2. For each of the 13 live demand conditions, run 4,000 independent representative paired trials, observing both modules even if one would suffice. Record path identities, readiness times, power traces, retries and common failures. Repeated observations on the same unit may require a clustered design and new thresholds.
3. Require **at most 63 missed starts per path per condition** across all 26 tests. This is the largest count whose binomial lower tail under a 2.3% miss probability is at most 0.025/26. Equivalently, each exact one-sided Clopper–Pearson availability lower bound must reach 0.977. At true availability 0.99 everywhere, a union bound gives at least 99.308% probability of passing all 26 tests. The zero-failure minimum of 299 in the JSON is a planning diagnostic only. Do not stop early or change sample sizes after seeing outcomes.
4. Use 0.025/40 tails on the simulation counts for the split-budget column. A union bound covers those intervals and the path tests jointly at ≥95% under their sampling assumptions, allowing pairing. That guarantee excludes the separate pilot, hardware representativeness, shutdown model, timing assumptions and unmeasured failure modes.

## Reproduce without new confirmation draws

From the repository root with the [V6 dependencies](../../requirements.txt) installed, run

```sh
python3 -B -m research.v6.phase10.isolation.check --check
python3 -B -m unittest tests.v6.test_phase10_isolation
```
