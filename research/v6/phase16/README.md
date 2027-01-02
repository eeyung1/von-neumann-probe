# Phase 16 · Does restoring one early production line close the gap?

**No.** The proposed one-generation restoration improved the expensive-transfer conditional estimate by 0.0036 percentage points. Even the simultaneous upper bound on its possible gain was only 0.0092 points. The proposed gain was about 0.39 points.

[Plan](plan.json) · [Counts and comparisons](results.json) · [Implementation](../../../simulator/v6/phase16/study.py) · [Tests](../../../tests/v6/test_phase16.py)

## Individual line loss

To isolate the suggestion, we held the [Phase 14](../phase14/README.md) assumptions fixed. Ordinary and reserve activations succeed with probability 0.995, cost 2 and 4 kWh respectively and have no extra delay. Retention is 0.99 per active line. After G1 or G2, detect the first transition with one or more retired lines. Pay for one attempt to restore exactly one of them. Failures consume the attempt and its energy. With probability 0.92 the line returns at the next boundary. A G1 retirement can therefore serve G3. Subsequent commissioning stays eager and the three-child fallback remains available.

| Expensive transfers | Conditional success | Joint success | Joint upper bound | Wins / losses with two regular stations |
|---|---:|---:|---:|---:|
| No restoration | 95.08674% | 94.61226% | 94.75633% | 0 / 0 |
| Founder pays 4 kWh | 95.08994% | 94.61544% | 94.75946% | 9 / 1 |
| Modules pay 2 kWh each | 95.09034% | 94.61584% | 94.75985% | 9 / 0 |
| Modules pay, immediate return | 95.09114% | 94.61663% | 94.76063% | 11 / 0 |

Each variant attempted 12,144 restorations and succeeded 11,134 times per 250,000 missions. Few changed whether the mission reached 50 conforming terminals with zero defective releases. Founder funding competes with two ordinary attempts. Module funding assumes that the existing 50 g isolation interfaces can direct energy without additional hardware or clearance risk. The modeled 260 kWh peak per module becomes 262 of 300 kWh. This is an optimistic energy allowance, with no physical demonstration. The immediate variant removes the full-generation wait as a sensitivity.

## Shared loss

A shared shock and an individual retirement are different events. In the table, a shared loss still stops production and conditional success is multiplied by 0.999⁵. Alternatively, even if a successful early intervention could rescue an entire fleet, a single eligible shock in the first two of five independent transitions has probability 2 × 0.001 × 0.999⁴. At 92% recovery that adds **at most 0.1833 percentage points** to joint success, even granting every rescued mission a perfect finish. A second shock ends production. This bound gives no credit for a missed generation.

## Evidence and decision

Seed 61601 uses 250,000 fresh matched missions per scenario, in blocks of 2,500. We minimize the four conditional service rates over the Phase 10 outage polytope. Clopper–Pearson tails of 0.05/160 cover both endpoints, five scenarios, four rules and four modes. Separately, 0.05/60 upper tails cover matched wins for the three interventions across all modes and scenarios. The difference of worst-case rates cannot exceed the largest conditional win probability, since losses are nonnegative and service weights sum to at most one. The control has no intervention and its gain field is unused.

Keep the Phase 15 primary design for fresh confirmation. It addresses outages at all five transitions and the expensive G3 transfer constraint. No extra early restoration is included.

```sh
python3 -B -m unittest tests.v6.test_phase16
OPENBLAS_NUM_THREADS=1 python3 -B -m simulator.v6.phase16 check --workers 6
```
