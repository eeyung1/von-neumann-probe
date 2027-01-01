# Phase 12 · Should expansion wait for a forecast of 50 terminals?

**Keep commissioning available pairs immediately in the current simulation.** Waiting when forecast output was below 50 reduced mission success in all 25 held-out profile and scenario comparisons. Selective three-child routing helped in 20 comparisons against fixed binary and gave identical observed outcomes in the five expensive-transfer comparisons. None of the configurations established a 95% lower bound across all five scenarios.

[Plan](plan.json) · [Held-out counts and learned decisions](results.json) · [Paired lower bounds](paired.json) · [Engine](../../../simulator/v6/phase12/engine.py) · [Tests](../../../tests/v6/test_phase12.py)

## Why this question differs from the capacity calculation

The [73.23% and 96.16% calculations](../phase10/workshops/STOCHASTIC.md) require every scheduled binary parent position to be filled, assuming successful builds. The [Phase 11 simulator](../phase11/README.md) allows missing positions and tests the actual mission outcome. A mission needs at least 50 conforming G6 probes by hour 14,400 and zero defective releases throughout the tree.

With permanent workshops and no fatal common event, extinction is impossible. A mean successor count r + s above one alone gives no such guarantee. For example, with independent retention and commissioning probabilities of 0.99 each, the unrestricted process has extinction probability (0.01/0.99)² per initial line.

**A last-step counterexample.** Suppose 13 permanent lines serve 25 available parents at the final decision. Twelve new lines can be attempted independently with 99% success. Grant perfect clearance and two good children per active line. Commissioning gives an expected 2 × (13 + 12 × 0.99) = 49.76 terminals, with probability 0.99¹² = 88.64% of reaching 50. Holding all contributions produces at most 26 terminals. This simplified example shows how even a perfect forecast of the mean can reject the only chance to succeed.

## Three decisions on matched missions

1. **Immediate.** Attempt all available pairs. As in Phase 11, use binary continuation when the first two founder releases succeed. Otherwise use the three-child continuation, which can route G3 jobs around missing G2 parents.
2. **Forecast threshold.** Use the same topology decision. At each G1–G5 boundary, bank all eligible contributions when the learned mean of conforming G6 output under immediate continuation is below 50. Reconsider them at the next boundary. Pending additions still arrive, unspent credits expire after G5 and fatal loss clears the bank.
3. **Fixed binary.** Commission immediately but always take the binary continuation. Keep the same prepaid routing charge and opportunity costs to isolate the effect of the choice.

All three retain the modeled two emergency clearance modules. This comparison does not vary their physical isolation. It compares explicit policies without claiming a global optimum.

## Held-out results

Each number is the smallest estimated mission success probability across the five stress scenarios after minimizing over the same Phase 10 outage distributions. The last two columns count scenarios whose lower confidence bound reached 95%.

| Starting lines and profile | Immediate | Forecast threshold | Fixed binary | Immediate passes | Threshold passes |
|---|---:|---:|---:|---:|---:|
| 2 independent | 95.1343% | 95.0464% | 94.2174% | 3/5 | 2/5 |
| 3 independent | 95.1742% | 95.0863% | 94.2573% | 3/5 | 2/5 |
| 2 shared commissioning | 91.3848% | 91.2929% | 90.4878% | 0/5 | 0/5 |
| 2 combined stress | 87.8801% | 85.8448% | 87.2397% | 0/5 | 0/5 |
| 3 combined stress | 93.6909% | 93.5431% | 92.8071% | 0/5 | 0/5 |

Every profile uses 99% commissioning success. Shared commissioning means all proposals at one boundary succeed or fail together. Combined stress uses independent commissions with 99% line retention, a 10% chance of one extra generation of delay per successful addition and 0.1% additional fatal loss probability per transition. All are illustrative inputs.

The largest practical penalty in this test came under combined stress with two lines. In the degraded scenario the threshold policy held contributions on 5,201 of 50,000 missions and made 26,948 fewer attempts overall. With both regular stations available, it gained three joint successes but lost 1,022 relative to immediate commissioning. The robust mission estimate fell by 2.0354 percentage points in that scenario. Fewer attempts can also reflect fewer descendants. This count cannot be converted directly to energy savings.

## Forecast, pairing and uncertainty

The [study](../../../simulator/v6/phase12/study.py) trains on 50,000 potential missions per scenario using seed 61201 and checks on a disjoint 50,000 using 61202. The same underlying draws pair configurations, service states and scenarios. The five profiles and five scenarios have separate decision tables. Each table uses prior immediate-policy trajectories. The forecast is a one-step policy comparison against immediate continuation, without repeated refitting on the test data.

At each boundary the observable key encodes generation, topology, on-time releases, available credits, active lines and pending additions. The first digit is twice the zero-based generation plus one for binary. Append the four counts in base 66. Future completions, hidden defects and the upcoming random draws are excluded. Each stored entry contains training count and mean. States with fewer than 40 training examples or no observations default to immediate commissioning. Holding can lead to such states. The rule is a specific approximation to a conditional forecast, with no assumed measured correlation matrix.

For training only, use a feasible clearance distribution with the primary available, backup outage probability p from the scenario, 1% controller loss and 97.7% readiness per independent emergency module. The two-station weight is 1 − p, mixed weight is p × 0.99 × (1 − 0.023²), and the remainder is one regular station. Final evaluation uses all four conditional service states and the full [outage polytope](../phase10/audit/polytope.py).

Mission intervals use exact binomial tails at 0.05/600 across 5 profiles × 5 scenarios × 3 policies × 4 states × 2 endpoints. They apply conditional on the fitted tables. The four modes are paired, so do not add their sample sizes. The smallest lower bound for three independent lines commissioning immediately is 94.8080%.

A [separate exploratory paired audit](paired.py) compares immediate commissioning with each alternative. Within each state, subtract an upper bound on alternative-only successes from a lower bound on immediate-only successes. Use 0.05/400 per tail across the two contrasts. Minimizing this difference over the common outage set gives a conservative lower bound on the difference of the two minima. All 25 immediate-versus-threshold bounds were positive, with the smallest at 0.0237 percentage points. The two confidence families are separate. These results do not establish superiority over every possible forecast or policy.

## Resource limit and next decision

Two and three initial lines are externally provisioned sensitivities. The [founder ledger](../phase10/isolation/README.md) has 66.54 kWh unallocated and zero mass margin after isolation. If one line already exists, a second would have at most 66.54 kWh and two extra lines at most 33.27 kWh each under an equal split, before other uses. No measured installation cost supports either choice. The model assumes the resources needed for expansion. To optimize under scarcity, price commissioning attempts, initial infrastructure and isolated power, then compare the incremental probability of mission success per resource consumed.

## Reproduce

Use Python 3.12 and the [pinned dependencies](../requirements.txt) from the repository root.

```sh
python3 -B -m unittest tests.v6.test_phase12
python3 -B -m simulator.v6.phase12 check --workers 4
python3 -B -m research.v6.phase12.paired
```

The replay refits the tables and reproduces the paired counts and bounds. Tests check Phase 11 parity, decision timing, credit conservation, a last-boundary counterexample and independent beta-quantile and linear-program calculations. Phase 10 confirmation draws are never rerun.
