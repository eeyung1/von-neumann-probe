# Phase 8 · Can emergency clearance keep the fleet above 95%?

**Four of five scenarios cleared the reliability target across the full stress range.** The expensive-transfer case remains inconclusive. Its worst-case estimate was 95.1214%, with a simultaneous interval of 94.9819% to 95.2582%. The design passed all five original scenarios. These results describe a synthetic model with uncalibrated hardware assumptions.

[Pre-trial commit](https://github.com/eeyung1/von-neumann-probe/commit/6690a23bb32693886e17f46453c8aada9ccb41cc) · [Protocol](PROTOCOL.md) · [Plan and seeds](plan.json) · [Selection record](lock.json) · [Results](results.json) · [Simulator](../../../simulator/v6/phase8) · [Tests](../../../tests/v6/test_phase8.py) · [Paper](../PAPER.md)

## Why add emergency stations?

A workshop needs clearance before producing its final children. In [Phase 7](../phase7/README.md), a common outage could take out both the primary station and its hot backup. That policy passed only one of five scenarios throughout the wider stress range.

Phase 8 keeps the hot backup and adds up to two emergency modules with separate power. Each takes six hours to start and serves at most 16 workshops. One module alone can support at most 32 final children, short of 50. Two can preserve enough capacity when both regular stations fail. A shared controller fault can still disable both modules. They cannot rescue a failed generation power supply.

## Selection before confirmation

We screened 27 choices on 25,000 synthetic missions per scenario. The objective was to maximize the smallest joint success rate over five scenarios and the declared uncertainty range. The table shows the best screening score for each layout.

| Emergency modules | Founder mass | Reserved energy | Lowest success estimate |
|---:|---:|---:|---:|
| 0 | 98.65 kg | 19,333.46 kWh | 93.2920% |
| 1 | 99.30 kg | 19,633.46 kWh | 93.3666% |
| 2 | 99.95 kg | 19,933.46 kWh | 95.0691% |

For each layout we varied the posterior quantile for historical outage risk and the threshold for switching to binary branching. **All nine settings for two modules tied on the worst-case score.** Expensive transfers already force binary continuation after two successful founder inspections. The prespecified tie-break picked the 99th percentile and a 1% threshold. Even zero failures in 40 historical tests trigger that rule. It selects binary continuation whenever both early children pass. The third child remains available after an early failure.

This result provides no evidence that responding to history improved the selected policy. Forecast bias cannot change an always-on trigger. A direct comparison with a fixed rule on identical hardware would clarify what the forecast adds.

## Confirmation

Success requires at least 50 conforming sixth-generation probes by hour 14,400 and zero defective releases in any generation. Each row uses one million fresh direct missions. The separate stress run uses 250,000 fresh draws per scenario, reusing each draw across eight combinations of alarm and available stations. Draws are also shared across scenarios within a stage, so the rows cannot be pooled as independent trials.

| Scenario | Direct successes | Direct rate | Direct lower bound | Worst estimate | Worst simultaneous interval | Stress decision |
|---|---:|---:|---:|---:|---:|---|
| Nominal | 953,541 | 95.3541% | 95.2851% | 95.4293% | 95.2915%–95.5643% | Pass |
| Degraded | 952,992 | 95.2992% | 95.2298% | 95.1949% | 95.0565%–95.3307% | Pass |
| Severe | 962,972 | 96.2972% | 96.2352% | 96.1704% | 96.0466%–96.2915% | Pass |
| Common failures | 961,665 | 96.1665% | 96.1035% | 96.0567% | 95.9311%–96.1796% | Pass |
| Expensive transfers | 952,040 | 95.2040% | 95.1339% | 95.1214% | 94.9819%–95.2582% | Inconclusive |

For the stress calculation we varied historical bias by ±10 percentage points, primary outage from 0 to 2%, regular-station coupling from independent to fully shared, and common controller loss from 0 to 5%. Module startup failure was fixed at 2% each conditional on controller survival. We minimized the estimate and each confidence bound separately using the [continuous mixture model](PROTOCOL.md). Exact binomial bounds use 90 one-sided tails at 0.05/90 for simultaneous coverage of at least 95% under the model.

In the expensive case, all four simulated service configurations yielded 238,221 successes out of 250,000 with the alarm on. At maximum coupling, both regular stations fail together with probability 0.02. Conditional on that loss, the chance both emergency modules start is 0.95 × 0.98². The estimate is therefore 0.952884 × (1 − 0.02 × (1 − 0.95 × 0.98²)) = 0.9512141661. The lower bound misses the requirement by 0.0181 percentage points. This does not establish that the true modeled probability falls below 95%.

## Tradeoffs and open questions

- Nominal success was 95.3541%, compared with 97.6500% in the earlier Phase 7 run. The studies used different draws and designs. This comparison cannot isolate the effect of emergency hardware.
- Missions with defective releases in multiple generations numbered 574, 653, 1,407, 2,058 and 2,056 per million respectively in table order. The objective gave no separate penalty for repetition. The earlier common-failure run recorded 1,471 per million.
- The two-module layout leaves only 0.05 kg and 66.54 kWh in the founder allocation. The assumed 0.65 kg and 300 kWh reservation per module needs a physical mass and power budget. Correlation between emergency controller loss and regular outages remains untested.
- A follow-up should freeze a paired comparison of forecast and fixed rules, test shared loss across both power systems, and size a fresh expensive-transfer confirmation for a prespecified precision. Keep the current inconclusive result in the record.

## Replay

From the repository root on `research/v6.0`, use Python 3.12 and the pinned dependencies. The check reruns selection and confirmation without rewriting either reference. The audit verifies counts, binomial tails and minima on a separate 26,691-point grid per scenario without importing the simulator.

```sh
python3 -m pip install -r research/v6/requirements.txt
python3 -B -m unittest discover
python3 -B -m simulator.v6.phase8 check --workers 4
python3 -B research/v6/phase8/audit.py
```

A successful replay establishes reproducibility of the calculations. The all-scenario stress criterion remains unmet. Independent review and physical calibration remain open.
