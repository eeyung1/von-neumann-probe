# V6 phase 4 · When does a third verifier help?

**A third verifier helped when it had an independent reference.** When it always shared an existing reference, the repeat count matched the two-bank design and joint success fell by 0.204 percentage points. Under severe downstream congestion, switching to a binary schedule avoided a hard capacity limit, although dedicated binary still performed better in that scenario.

[Protocol](PHASE4_PROTOCOL.md) · [Inputs](phase4-plan.json) · [Full scores and intervals](phase4.json) · [Phase 3](PHASE3.md)

The study uses ρ = 0.9 environmental persistence and 50% defect inheritance. A successful mission releases at least 50 conforming G6 probes and no defective in any generation. A repeat means a mission released defectives in two or more generations. All prices, delays and fault probabilities are synthetic.

## 1. Reference dependence

A and B retain their shared fault environment. In a fraction q of missions, C takes the complete reference history of either A or B with equal probability. In the remainder, C draws an independent history. This keeps marginal fault rates unchanged. Each bank has five voters. The third bank also costs time, energy, mass and prevention effort.

At 1.5× transfer cost, with full return flights and no downstream clearance delay, all adaptive missions retained three initial children. Results use the same 150,000 fresh missions per row.

| C shares a reference | AB success | ABC success | ABC gain in percentage points, simultaneous 95% bounds | AB repeats | ABC repeats |
|---|---:|---:|---:|---:|---:|
| Never | 96.724% | 96.951% | +0.227 [0.129, 0.324] | 151 | 5 |
| Half of missions | 96.724% | 96.742% | +0.018 [−0.063, 0.099] | 151 | 80 |
| Always | 96.724% | 96.520% | −0.204 [−0.247, −0.160] | 151 | 151 |

With half sharing, ABC prevented 71 repeat missions relative to AB while its joint success interval spanned zero. The grid does not establish a precise independence threshold. The comparison includes the third bank's cost.

## 2. Carrier returns and clearance queues

With fully shared references, 1.5× price and no clearance time, requiring a return flight of 22.5 hours at 10 kW reduced completed ABC transfers from 15,105 to 14,307. Time denials rose from 2 to 800. Joint successes fell from 144,954 to 144,780. These are descriptive comparisons across paired cells.

At 2.7× and half sharing, each full round trip needs 810 kWh outbound and 405 kWh back. Adding the ABC build's 18,893.46 kWh exceeds the 20,000 kWh slot cap. All 15,335 requests with spare capacity failed the energy check. No transfers took place.

**A second bottleneck appears at G6.** A three-child ABC schedule gives each workshop two 1,107.69-hour shifts. Each build takes 1,085.5 hours. A shared station clearing one workshop every 2.5 hours can clear at most 17 workshops early enough to complete a second child. Even granting a first child to all 32 workshops yields at most 49 terminals. The target is 50. The bound is generous because three second-child reservations are absent. A deterministic perfect-build test produces 47 with the declared queue order.

## 3. Switch after the first two G1 decisions

The adaptive fleet pays the routing setup cost before launch. If both initial children pass and the known round-trip budget or full clearance queue is infeasible, it continues with binary branching. Otherwise it attempts the third child. Both paths share the first two builds, outcomes and prevention costs. The controller cannot see a hidden defect, future handoff or failure.

| Fresh check, 150,000 missions each | Always three ABC | Adaptive ABC | Dedicated binary ABC | Adaptive binary choices |
|---|---:|---:|---:|---:|
| Independent C, 1.5×, full return, no clearance delay | 96.951% | 96.951% | 94.937% | 0 |
| Half sharing, 2.7×, full return, no clearance delay | 93.667% | 94.495% | 94.735% | 147,603 |
| Full sharing, 1.5×, no return, 2.5-hour clearance | 0% | 94.293% | 94.531% | 147,609 |

In the last row, switching recovered 141,439 successful missions compared with always three. Dedicated binary achieved 357 more successes than the adaptive policy. The adaptive fleet had already spent effort keeping the third-child option available. The switching rule is one testable policy and has no claim to optimality.

## 4. Stress screen and independent calculations

The screen tested 24 combinations of reference sharing, transfer prices, return journeys and clearance durations. Each combination used 25,000 paired synthetic missions. The score is failures plus ten times repeat missions. Lower is better. Each row shows that policy's most costly screen cell. Ties use the first cell name in sorted order.

| Policy | Sharing | Price | Return | Clearance | Worst score |
|---|---:|---:|---|---:|---:|
| Adaptive AB | 50% | 2.7× | Full | 0 h | 1,652 |
| Dedicated binary ABC | 100% | 1.5× | None | 0 h | 1,692 |
| Adaptive ABC | 100% | 1.5× | None | 2.5 h | 1,750 |
| Always three ABC | 100% | 1.5× | None | 2.5 h | 25,250 |

Adaptive AB had the lowest worst score on this finite screen. Six cells entered the fresh check, covering the selected worst cases and the reference sensitivity comparison. This recheck cannot certify the maximum over untested conditions. Paired intervals cover 36 check contrasts simultaneously, conditional on the model. They exclude uncertainty about physical inputs.

The [audit](../../simulator/v6/audit4.py) integrates the joint Gaussian reference law and enumerates all 32 vote patterns for one bank. For a known defective presented to ABC, the predicted false acceptance probabilities were 0.0787%, 0.8165% and 1.5543% as sharing increased. A separate simulation observed 222, 2,458 and 4,683 acceptances per 300,000 challenges. These conditional probabilities differ from mission-level defect rates.

An exact rational carrier schedule matched 1,024 cases covering every G2 survival mask at the handoff extremes. A scalar absolute-time schedule matched 1,536 downstream cases. These internal calculations provide independent checks of specific model components. External review, physical calibration and a distribution for real logistics costs remain open.

## Replay

Use the [V6 dependencies](requirements.txt) and run from the repository root.

```sh
python3 -B -m unittest discover
python3 -B -m benchmarks
python3 -B -m simulator.v5.replay --workers 6
python3 -B -m simulator.v6 --check
python3 -B -m simulator.v6.phase2 --check
python3 -B -m simulator.v6.phase3 --check
python3 -B -m simulator.v6.phase4 --check
```

Omit the last command's `--check` to print all scores. The research priority is to measure reference overlap, carrier energy and clearance throughput before using this policy comparison to make a hardware choice.
