# Where can a repair reserve come from?

**31 December 2026 · Exploratory simulation · Physical decision unresolved**

At the same modeled cost of three effort units, moving protection away from the first generation (G1) lost 1,602 successes per million compared with prevention alone. Moving protection away from G2 instead gained 1,402. G1 losses remove 32 terminal positions and cannot be repaired under this policy. A G2 failure can still receive the single allowed recovery. This difference in what can be repaired matters when choosing where to economize.

## Result at a fixed cost

P2 protects the first seven builds and closes failed slots. P6 starts with the same schedule and can attempt one G2 recovery. A win means only P6 met every mission criterion. A loss means only P2 did. All totals include missions that never needed recovery.

| P6 source of effort | P6 successes | Wins | Losses | Net per million | Conservative lower gain per million |
|---|---:|---:|---:|---:|---:|
| No debit, control | 962,805 | 1,688 | 0 | +1,688 | +1,549 |
| Three units from G1 | 959,515 | 1,684 | 3,286 | −1,602 | −1,926 |
| Three units from G2 | 962,519 | 1,686 | 284 | +1,402 | +1,211 |
| Three units across G1 and G2 | 962,001 | 1,687 | 803 | +884 | +655 |

P2 achieved 961,117 successes per million in each comparison. All three hardware designs gave the same success counts with different resource consumption. They shared the same draws and remained within the same feasibility limits. Each row applies separately to A, B and C. Do not pool the three counts as independent evidence.

## How much effort can move?

The exact calculation gives the following break-even points under the stated assumptions. At the threshold, P6 ties P2. Larger debits favor P2. Each total is divided evenly across the indicated slots.

| Source | Slots affected | Total debit at tie | Share of planned effort | Affected slot yield at tie |
|---|---:|---:|---:|---:|
| G1 | 2 | 2.0142 | 1.095% | 99.8631% |
| G2 | 4 | 8.0314 | 4.368% | 99.6276% |
| G1 and G2 | 6 | 5.1901 | 2.823% | 99.8812% |

These percentages use the full 183.8834 units of planned effort as denominator. The units come from the [V5 sensitivity curve](../../BLUEPRINT_V5.md). They have no established conversion to kilograms, labor, power or money. The experiment varies an additional cost of keeping recovery ready. Ordinary repair and transfer costs remain charged under the original physical ledger.

Near a tie, a small observed lead can be inconclusive. With two units taken from G1, P6 won 1,687 missions and lost 1,655. Its observed gain was 32 per million, but its conservative lower limit was −238 per million. The exact model predicts about 19 extra successes per million at that cost. Neither calculation establishes a measured improvement in a real fleet.

## Reproduction and model checks

[Inputs](reserve-cost.json) · [33 comparisons](results/reserve-cost.json) · [Exact check of 21 original cells](results/exact.json) · [Original benchmark](DEVELOPMENT.md)

1. Reuse the [development law](development.json) and its one million indexed missions. Charge P6 a total debit d, even on missions where no repair occurs. For k affected early slots, each failure probability becomes 0.0005 × exp(d/k). P2 is unchanged. Both policies keep the same total planned effort after including the reserve. All later yields, kit allocations, deadlines and fault laws remain fixed.
2. Use the same potential outcomes across each comparison. If an affected build now fails, recover its original indexed repair draw even when the baseline did not need it. Keep policy decisions chronological. The full event engine is checked against the compressed calculation on fixed examples.
3. Calculate a separate exact expectation using probability polynomials for the live G3 to G6 tree. At each slot, a failure contributes zero descendants. A successful conforming release contributes its descendant distribution weighted by yield times the probability of avoiding a defect. A defective release contributes no mass to the joint success probability. For a capacity-eight intervention retain only the first G3 child below the repaired position.
4. Let a be the intact-tree weight and b the sum of the four one-failure rescue weights. Both include survival of outages and six clean early releases. The rescue weights include functional repair. With yields x in G1 and y in G2 the joint success probability is x² × [a y⁴ + b (1 − y) y³]. A G1 loss or multiple G2 losses cannot reach 50. The derivative in y has the sign of 4 a y + b (3 − 4 y), positive throughout the modeled range when b < 4 a. The solver checks this condition before bisecting for the break-even debit.
5. The exact no-debit probabilities are 96.08046% for P2 and 96.24771% for P6. Their difference predicts 1,672.5 additional successes per million. All original cells fall within 1.91 marginal simulation standard errors of the calculation. These checks use a separate implementation of the same assumptions. They do not constitute external peer review.
6. For the 11 exploratory settings including one common control, each design uses one-sided exact binomial limits with tail probability 0.05/(9 × 11). The gain limit subtracts the upper loss limit from the lower win limit. The exploration reuses public development data. It does not change the original primary family, select a new policy or use evaluation draws.

Run from the repository root with CPython 3.12 or later. The reference version for formal V4 replay remains 3.14.4.

```sh
python3 -B -m unittest discover
python3 -B -m benchmarks
python3 -B -m simulator.v5.replay --workers 4
```

To inspect only these calculations use `python3 -B -m simulator.v5.exact` and `python3 -B -m simulator.v5.reserve_cost --workers 4`. The paired sensitivity runner accepts `--trials 1000` for a short, explicitly incomplete run.

Starting snapshot `533e9d7`. Exact calculation `da42d56`. Reserve analysis `cb3ac95`. Calibration intake `a1670d1`. The original V4 reference and V5.0 protocol are unchanged.

## Next evidence needed

Use the [calibration intake](intake/README.md) to register opportunities by site, batch and shared dependency before fitting. Measure first-attempt yields for comparable builds with and without reserve allocation, identify the source of that allocation and retain failed or refused attempts. Estimate how readiness affects G1 and G2 separately. The result is especially sensitive to losing G1 protection. Physical calibration, a justified uncertainty set, independent review and a frozen holdout are still needed before recommending P6.
