# Phase 7 · When does a forecast meet the 95% reliability target?

**The locked one-backup policy passed all five original synthetic scenarios. It failed the wider uncertainty test.** In the original degraded scenario, the smallest simultaneous lower bound was 95.0881%. With biased readiness tests and correlated station failures, the same scenario fell to an estimated 90.6936%. Keep this policy as a candidate for further testing. The evidence does not support replacing Phase 5 across the declared range.

[Pre-trial commit](https://github.com/eeyung1/von-neumann-probe/commit/e867b927cb5257a6043e59c7c037a815b0883c8b) · [Protocol](PROTOCOL.md) · [Parameters](plan.json) · [Frozen manifest](lock.json) · [All results](results.json) · [V6 paper](../PAPER.md)

## 1. Frozen decision

The [Phase 6 diagnostics](../PHASE6.md) identified a policy with one immediately available backup module and no cold standby. It reserves 98.65 kg and 19,333.46 kWh in the founder slot. It retains dynamic inspection, an early branching choice and terminal reassignment.

The controller estimates capacity risk from 40 independent historical tests. At least two failures put the posterior mean above 5%. If both early children pass and this trigger fires, the fleet continues with binary branching. Otherwise it attempts the third child unless the existing cost rule requires binary continuation. A failed early build keeps the third-child option. Actual future availability is hidden.

The comparator has the same hardware and running costs but no risk trigger. The protocol froze the policy, two new seeds and all pass criteria before evaluation. Neither the cutoff nor the design was selected using these results.

## 2. Direct confirmation

Each row uses one million fresh paired missions. Success requires at least 50 conforming G6 probes by hour 14,400 and no defective release in any generation. The same underlying draws are reused across scenarios. Counts should not be pooled as five million independent observations.

| Scenario | Candidate successes | Candidate rate | Simultaneous interval | Phase 5 rate | Gain in percentage points |
|---|---:|---:|---:|---:|---:|
| Nominal | 976,500 | 97.6500% | 97.6020–97.6974% | 97.6500% | 0 |
| Degraded | 951,560 | 95.1560% | 95.0881–95.2232% | 87.3309% | +7.8251 |
| Severe | 960,343 | 96.0343% | 95.9726–96.0954% | 70.2720% | +25.7623 |
| Common failures | 959,118 | 95.9118% | 95.8492–95.9738% | 70.1748% | +25.7370 |
| Expensive transfers | 952,849 | 95.2849% | 95.2179–95.3513% | 95.2849% | 0 |

The paired lower gains were 7.6871, 25.5819 and 25.5567 points for degraded, severe and common failures. The nominal backup never fails, so its readiness history cannot trigger a switch. In the expensive case, the energy check already forces binary continuation after two successful founder inspections. Both pairs of policies agreed on every mission in these two scenarios. The stricter replacement rule requires a positive lower gain in every scenario, so the two ties also prevent replacement.

### Failure accounting

| Scenario | Binary choices | Below 50 | Any defective release | Both | Repeated releases | Phase 5 repeats |
|---|---:|---:|---:|---:|---:|---:|
| Nominal | 0 | 20,795 | 2,754 | 49 | 614 | 614 |
| Degraded | 972,465 | 45,370 | 3,192 | 122 | 691 | 691 |
| Severe | 984,393 | 36,215 | 3,477 | 35 | 1,471 | 1,425 |
| Common failures | 984,420 | 36,132 | 4,784 | 34 | 2,128 | 2,068 |
| Expensive transfers | 984,420 | 42,410 | 4,779 | 38 | 2,126 | 2,126 |

Subtract the overlap once to reconcile failures. A repeat means defective releases in two or more generations. The forecast gained joint successes in severe and common failures while increasing the observed repeat count by 46 and 60 per million respectively. These repeat comparisons are descriptive.

## 3. Stress analysis

The original model leaves the primary station available whenever the generation has power. With just one backup, the earlier common-shock fraction cannot change its marginal outage rate. We therefore tested a separate terminal-stage fault model.

- Vary the historical outage rate by −10 to +10 percentage points relative to actual backup risk, clipped to [0, 1].
- Allow a G6 primary outage probability of 0–2%. Keep the backup marginal fixed. Vary station coupling from independent draws to a common uniform draw. A shared uniform aligns the outages as far as the two marginal rates allow.
- With either station available, it can serve the queue alone. Losing both prevents terminal clearance. The controller receives no advance warning of these new primary outages.

On a separate seed, 250,000 paired draws per scenario estimate the four outcomes given the forecast trigger and G6 station count. The [protocol](PROTOCOL.md) combines these probabilities over the continuous range. Worst cases are calculated separately for each column. The interval bounds for a minimum come from minimizing the lower and upper surfaces separately.

| Scenario | Worst bias only | Worst station faults only | Worst combined success | Simultaneous interval for combined minimum |
|---|---:|---:|---:|---:|
| Nominal | 95.5970% | 96.4005% | 95.4854% | 95.3548–95.6134% |
| Degraded | 92.0607% | 93.2732% | 90.6936% | 90.5660–90.8189% |
| Severe | 96.0530% | 94.1417% | 94.1414% | 94.0205–94.2600% |
| Common failures | 95.9231% | 94.0141% | 94.0139% | 93.8908–94.1344% |
| Expensive transfers | 95.3268% | 93.4203% | 93.4203% | 93.2888–93.5493% |

In each of the four failing rows, even the upper bound on the minimum is below 95%. These are failures of the robustness requirement within this simulation. The bounds do not establish how often a real system would encounter any of these conditions.

### Why the degraded scenario is sensitive

The actual backup outage probability is 15%. With unbiased historical tests, two or more failures occur with probability 98.79%. If those tests indicate only 5% risk, the trigger probability falls to 60.09%. More fleets then commit to the shorter three-child schedule. With just one working G6 station, the conditional success estimate is 28.8508% without the trigger and 94.5940% with it.

For the combined minimum in this scenario, the historical rate falls by 10 points, primary outage probability reaches 2%, and station coupling is maximal. Every primary loss then coincides with a backup outage. The nominal case behaves differently. With zero backup outages, overly pessimistic histories cause unnecessary binary decisions.

### Exploratory operating margins

After the frozen analysis, solving the degraded scenario's point-estimate equation at 95% gives two useful sensitivity markers. With no primary outage, understating the historical outage probability by about **2.39 percentage points** consumes the estimated margin. With unbiased histories and maximal station coupling, a primary outage probability of about **0.159%** does the same. These are separate one-variable estimates from the conditional sample. They are not qualification limits or measured component tolerances.

## 4. Verification and scope

The study uses simultaneous 95% coverage across 60 one-sided binomial tails. The bounds include sampling uncertainty under the stated distributions. They do not cover physical calibration, alternate fault models or uncertainty about deployment costs. No external evaluation data or V5 confirmatory draws were used.

The independent [post-run calculation](audit.py) checks the probability limits directly with binomial tails, reconciles wins and losses and evaluates a separate grid with up to 42,687 combinations per scenario. The analytical extrema, rather than the grid resolution, determine the reported continuous-range bounds.

From the repository root with the [pinned dependencies](../requirements.txt), run

```sh
python3 -B -m unittest discover
python3 -B -m simulator.v6.phase7 check --workers 5
python3 -B research/v6/phase7/audit.py
```

The replay checks the manifest before simulation and compares all output fields without overwriting the saved data. The most useful next experiment is to test a conservative forecast against biased readiness histories while protecting terminal clearance against a shared outage. It needs a new protocol and fresh data.
