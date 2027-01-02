# Phase 11 · Workshop capacity inside the mission simulator

**Two starting lines and 99% independent commissioning gave mission estimates above 95% in all five scenarios. Three simultaneous lower bounds cleared 95%.** The degraded and expensive-transfer cases remain inconclusive. With one commissioning outcome shared across a generation, all five upper bounds fell below 95% at the same marginal commissioning probability.

[Inputs](plan.json) · [Counts, bounds and source digests](results.json) · [Mission engine](../../../simulator/v6/phase11/mission.py) · [Workshop transitions](../../../simulator/v6/phase11/workshops.py) · [Tests](../../../tests/v6/test_phase11.py)

This is a fresh exploratory simulation. The [Phase 10 confirmation](../phase10/README.md) remains unchanged. Its larger sample and smaller comparison family gave narrower intervals. Its five passes apply to the system with available fabrication capacity.

## What changes in a mission

The [earlier capacity study](../phase10/workshops/STOCHASTIC.md) required every scheduled parent position to be filled. Here each mission succeeds if at least 50 conforming G6 probes finish by hour 14,400 and no defective probe was released in any generation. A shortage can cost a few children without failing the mission.

1. Start with the specified number of reusable production lines. Each generation assigns them to released parents with power, earliest available parent first, then parent ID. A line serves one parent for that generation. Unassigned parents cannot build. Existing transfer rules can still redirect eligible jobs.
2. Apply the original yield, inheritance, inspection, power, G3 transport, clearance queue, late G6 reassignment and deadline rules. Use the same two emergency clearance modules and cutoff zero. The first two founder releases determine the binary or flexible continuation. Production lines and emergency clearance modules are distinct resources.
3. Each released child contributes once toward expansion. Pool contributions across generations. Each pair funds one attempt, even when that attempt fails. A child arriving after the boundary contributes at the following boundary. The fleet cannot see latent defect labels. Any defective release still disqualifies the mission.
4. At each of five boundaries, independently retain old lines and try to commission additions. A successful addition is available next generation unless delayed one further generation. Pending lines survive the wait. Existing and new lines remain separate from the pending count. A fatal fleet event destroys all capacity including pending lines and prevents recovery.
5. Reuse the identical G1–G5 history for all four terminal service states. Combine their success rates with the [Phase 10 outage model](../phase10/audit/polytope.py) at d = 0.01, λ = 0.01 and q = 0.003. The additional fatal event is an independent hypothetical loss of fabrication capacity, outside that clearance model.

## Paired pilot results

Each percentage in the five scenario columns is the minimum estimated mission probability over admissible outage distributions. The lower column is the smallest simultaneous lower bound across the five scenarios. Decisions count scenarios in the order **pass / inconclusive / below**. Pass requires a lower bound ≥95%. Below requires an upper bound <95%.

| Initial lines and assumptions | Nominal | Degraded | Severe | Common | Expensive | Lower | Decisions |
|---|---:|---:|---:|---:|---:|---:|---:|
| 32 fixed, original control | 95.3998% | 95.2330% | 96.2046% | 96.0768% | 95.1093% | 94.8579% | 3 / 2 / 0 |
| 1, perfect commissioning | 94.9159% | 94.7491% | 95.7197% | 95.5938% | 95.1093% | 94.4891% | 2 / 3 / 0 |
| 1, independent | 91.5989% | 91.4391% | 92.3618% | 92.2469% | 91.7933% | 91.1130% | 0 / 0 / 5 |
| 2, independent | 95.3188% | 95.1522% | 96.1198% | 95.9950% | 95.0574% | 94.8047% | 3 / 2 / 0 |
| 2, shared batch | 91.5828% | 91.4216% | 92.3504% | 92.2305% | 91.2969% | 90.9683% | 0 / 0 / 5 |
| 2, retention loss | 94.8858% | 94.7227% | 95.6805% | 95.5566% | 94.6678% | 94.4059% | 2 / 1 / 2 |
| 2, delay | 91.3948% | 91.2300% | 92.1992% | 92.0913% | 91.3988% | 90.9004% | 0 / 0 / 5 |
| 2, combined | 87.9128% | 87.7493% | 88.6626% | 88.5448% | 87.9139% | 87.3674% | 0 / 0 / 5 |
| 4, combined | 94.6998% | 94.5309% | 95.4956% | 95.3638% | 94.4301% | 94.1627% | 2 / 0 / 3 |
| 6, combined | 94.8868% | 94.7207% | 95.6833% | 95.5555% | 94.5939% | 94.3303% | 2 / 1 / 2 |

- Independent commissioning succeeds with probability 0.99 per proposal. The shared batch gives every attempt at one boundary the same success outcome, redrawn at the next boundary.
- Retention loss adds 1% loss per active line per boundary. Delay adds a 10% probability of waiting an extra generation per successful addition. Each single stress uses independent 99% commissioning.
- Combined includes both stresses, independent 99% commissioning and an additional 0.1% fatal loss probability per boundary. These rates are hypothetical. No physical calibration is implied.
- The control has 32 permanent lines and no additions. Its recorded attempts are potential pairs with commissioning disabled. Its joint, shortfall and defective-release outcomes matched the original simulator for every scenario, draw and service state.

### Why commissioning dependence matters

In the expensive-transfer scenario with both regular clearance stations available, independent commissioning from two initial lines blocked at least one parent in 3,444 missions. **3,321 of those missions still succeeded.** Shared commissioning blocked a parent in 3,944 missions and none of those succeeded. Comparing these conditional results to the same control gives 53 losses and one gain for independent commissioning, versus 3,817 losses and no gains for shared batches. Reducing the number of builds can also change queues or avoid a defective release.

The two-line independent case gave an expensive-transfer interval of **94.8047% to 95.3017%**. Adding lines alone did not resolve combined stress. With six starting lines, expensive transfers reached only **94.8493% at the upper endpoint**. The additional fatal probability alone implies 1 − 0.999⁵ ≈ 0.499% exposure over five transitions. Extra lines cannot protect against that event.

## Reproducibility and scope

The [runner](../../../simulator/v6/phase11/study.py) uses seed **61101**, 100,000 potential missions per scenario in 40 blocks of 2,500. Each row is paired across configurations, service modes and scenarios. The workshop stream uses [seed, block, 11, generation] with zero-based block and generation. Do not pool counts across these paired evaluations. The family comprises 10 configurations × 5 scenarios × 4 modes × 2 endpoints. Each one-sided Clopper–Pearson tail uses 0.05/400 = 0.000125. A union bound gives at least 95% simultaneous coverage under the sampling model. Each endpoint is minimized separately. The confidence guarantee covers simulated probabilities only.

Fleet counts are per scenario before terminal service. Blocked counts missions with any denied parent. Blocked parents counts events. Commissioned counts new lines that entered service by G6, excluding initial lines. Conditional counts include total conforming G6 output, joint successes, shortfall and defective-release counts and their overlap. Wins and losses are paired joint outcomes relative to the 32-line control. These paired diagnostics are descriptive.

The model assumes a funded stream of construction resources. It omits the mass and assembly costs of seed lines, physical commissioning, extraction and power distribution. A contribution represents permission to attempt construction. The [infrastructure accounting limits](../phase10/workshops/README.md) still apply. The next comparison should isolate shared loss from commissioning delays and price the starting lines before optimizing the policy.

From a clean checkout using Python 3.12 and the [pinned dependencies](../requirements.txt), run

```sh
python3 -m pip install -r research/v6/requirements.txt
python3 -B -m unittest tests.v6.test_phase11
python3 -B -m simulator.v6.phase11 check --workers 4
```

The unit audit checks saved counts against beta quantiles and the independent eight-state linear program. The full check replays Phase 11 and verifies the input manifest, aggregated counts and bounds. It never runs the reserved Phase 10 confirmation. Use the run action in place of check to emit JSON to standard output.
