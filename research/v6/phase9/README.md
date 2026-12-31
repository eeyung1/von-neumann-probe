# Phase 9 · What if regular and emergency stations lose power together?

**Only the nominal scenario met the 95% target under the worst permitted overlap of regular outages and emergency shutdowns.** The other four had upper confidence bounds below 95%. This result requires no increase in the individual outage rates. The timing of the losses matters because an emergency module is most valuable when the regular stations are unavailable.

[Pre-trial commit](https://github.com/eeyung1/von-neumann-probe/commit/2f8b8b5426d85249e86b7a0c7797cda2b4b36638) · [Protocol](PROTOCOL.md) · [Plan](plan.json) · [Frozen inputs](lock.json) · [Results](results.json) · [Code](../../../simulator/v6/phase9) · [Tests](../../../tests/v6/test_phase9.py)

## What changes when outages overlap?

In the four non-nominal scenarios, the worst case has a 2% chance that both regular stations fail and a 5% chance of common emergency shutdown. Under independence, both events occur together in **0.10%** of missions. At maximum overlap they occur together in **2%** of missions. That is a twentyfold increase in simultaneous shutdowns at unchanged marginal rates. In the nominal scenario the regular backup never fails, so this particular failure path is absent.

The table reports the worst case across the previous ranges for primary outages, regular-station dependence and emergency shutdown. “Independent” applies only to the relationship between the common emergency shutdown and the regular station state. Both columns use the same fresh sample and the same fixed policy.

| Scenario | Independent estimate | Independent interval | Maximum dependence estimate | Maximum dependence interval | Decision at maximum |
|---|---:|---:|---:|---:|---:|
| Nominal | 95.3633% | 95.2994%–95.4267% | 95.3486% | 95.2846%–95.4121% | Pass |
| Degraded | 95.1302% | 95.0660%–95.1938% | 93.3722% | 93.3090%–93.4348% | Below |
| Severe | 96.1273% | 96.0699%–96.1840% | 94.3607% | 94.3043%–94.4165% | Below |
| Common failures | 95.9987% | 95.9404%–96.0564% | 94.2345% | 94.1772%–94.2912% | Below |
| Expensive transfers | 95.0465% | 94.9818%–95.1107% | 93.3091% | 93.2455%–93.3721% | Below |

The expensive-transfer scenario remains inconclusive under independence. Its lower bound was 94.9818% on fresh draws, compared with 94.9819% in Phase 8. These estimates come from different sample sizes and simultaneous confidence procedures. Under maximum overlap, its estimated success falls to 93.3091%. In that case 98% of missions avoid total regular loss, and every measured service state with sufficient clearance had 952,134 successes per million. Their product is 0.98 × 0.952134 = 0.93309132.

## How much shared loss can the design tolerate?

We ran two separate tests. In the first, λ moves the outage distribution from independence toward the most damaging overlap that preserves the marginal probabilities. A weight of 10% means 90% independent and 10% worst-case joint distribution. It does not mean a 10% outage probability. In the second test, an **additional** independent G6 blackout disables all clearance for the mission. This costs a fraction of otherwise successful missions. We did not combine the tests.

The passing limit uses the simultaneous lower bound. The estimate limit ignores sampling uncertainty. “Already short” means the lower bound was below target before the new stress. “Full range” means even maximum overlap stays above target.

| Scenario | Largest λ passing | Largest λ at or above 95% estimate | Largest extra blackout passing | Extra blackout at 95% estimate |
|---|---:|---:|---:|---:|
| Nominal | Full range | Full range | 0.3142% | 0.3810% |
| Degraded | 3.7546% | 7.4060% | 0.0694% | 0.1369% |
| Severe | 60.5980% | 63.8101% | 1.1137% | 1.1727% |
| Common failures | 53.3347% | 56.6080% | 0.9802% | 1.0403% |
| Expensive transfers | Already short | 2.6792% | Already short | 0.0490% |

The degraded case is the most sensitive of the four that passed at independence. Its lower bound reaches 95% at λ ≈ 3.7546%. At the worst regular outage rates, that moves the conditional chance of emergency shutdown given both regular stations are down from 5% to about **8.57%**. Separately, an extra blackout probability of about **0.0694%** per mission exhausts the same margin. A 2% additional blackout leaves every scenario below target, even using the upper confidence bounds.

**What to measure next.** Record emergency shutdowns specifically during simultaneous regular outages. Distinguish a shared power feed, protection trip or control path from individual startup failures. Compare the current layout with a physically isolated emergency path under the same mass, energy and timing constraints. The model cannot tell us how often these events occur in hardware.

## What was held fixed

The two emergency modules keep their separate power packs, six-hour startup and 16-workshop cap. Each has a 2% startup failure rate conditional on the common service being available. One module alone can support at most 32 children. With both regular stations down, the mission therefore needs both emergency modules. The model still includes the original generation-wide fabrication failures. The new tests affect only final clearance.

The [Phase 8](../phase8/README.md) policy always triggers. If both early children pass inspection it continues with binary branching. We made no new policy choice. A successful mission delivers at least 50 conforming probes by hour 14,400 without releasing a defective probe in any generation.

We ran one million new potential missions per scenario, up from 250,000 in the previous conditional stress study. Each draw was replayed in four station configurations. Draws are shared across scenarios and configurations. The 20 conditional rates have simultaneous exact binomial bounds using 40 one-sided tails at 0.05/40. These bounds propagate to every mixture because the weights are nonnegative. An upper bound below 95% is evidence against the target. An interval crossing 95% is inconclusive. The intervals quantify simulation noise under the assumptions.

## Reproduce

From the repository root on `research/v6.0`, use Python 3.12 with the pinned dependencies.

```sh
python3 -m pip install -r research/v6/requirements.txt
python3 -B -m unittest discover
python3 -B -m simulator.v6.phase9 check --workers 4
python3 -B research/v6/phase9/audit.py
```

The replay verifies the frozen inputs, conditional counts, stress estimates and limits. The [audit](audit.py) independently minimizes over eight joint states of the primary, backup and emergency shutdown with a linear program. It checks estimates, binomial tails, threshold crossings and decisions. This is a numerical cross-check within the project. Physical calibration and external review remain open.
