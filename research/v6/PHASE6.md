# Phase 6 · Does a capacity forecast protect the 95% mission target?

**Decision: keep Phase 5 as the comparison policy.** The frozen Phase 6 selection cleared the 95% lower-bound requirement in three of five synthetic scenarios. It missed in nominal and degraded conditions and lost to Phase 5 in nominal conditions. Neither design has established 95% reliability across the full scenario set.

[Pre-validation commit](https://github.com/eeyung1/von-neumann-probe/commit/88f2bb91c6f25818152cedfec97b8d14baf889a2) · [Protocol](PHASE6_PROTOCOL.md) · [Plan](phase6-plan.json) · [Selection record](phase6-lock.json) · [Validation counts](phase6.json) · [V6 paper](PAPER.md)

## 1. Why the selection matters

The [Phase 5 study](PAPER.md) found that a third founding child was valuable when two clearance stations could serve the final generation. If a backup failed late, the shorter three-child schedule could leave too little time to finish 50 conforming probes. Phase 6 models an advance capacity forecast, automatic standby startup and the cost of carrying additional modules.

The optimization selected **the primary station alone**. With no auxiliary capacity, the installed-capacity check already triggers the binary path whenever both early children pass. This policy still uses dynamic verification and retains the three-child option if an early attempt fails. The forecast and cold activation do not drive its performance. We evaluate their effects separately in section 4.

The screen minimized the largest scenario loss across five sets of 30,000 missions each. Loss counts each unsuccessful mission once and adds ten for a defective release in multiple generations. The comparison below shows the best cutoff within each feasible layout. The sum across scenarios is a descriptive secondary measure.

| Extra modules | Founder slot kg | Founder slot kWh | Forecast cutoff | Worst loss | Sum of losses |
|---|---:|---:|---:|---:|---:|
| None | 97.70 | 18,893.46 | Disabled | 2,015 | 9,288 |
| One hot | 98.65 | 19,333.46 | 5% | 2,031 | 8,033 |
| One hot and one cold | 99.30 | 19,633.46 | 5% | 2,042 | 8,115 |
| Two hot | 99.60 | 19,773.46 | 5% | 2,054 | 8,083 |
| Two hot and one cold | 100.25 | 20,073.46 | Infeasible | — | — |

The largest configuration exceeded both the 100 kg and 20,000 kWh caps. The winning margin over a single hot backup was only 16 loss units in the worst cell. The one-hot policy had the lowest summed loss. This is evidence that the objective matters, and a small difference in training counts cannot establish a unique physical optimum.

## 2. Independent synthetic validation

The code, assumptions, policy choice and seed schedule were committed before the validation run. The five scenarios each used 1,000,000 new paired missions. The same potential draws were reused across scenarios. Their counts must not be pooled. Each mission requires at least 50 conforming G6 probes, a 14,400-hour deadline and zero defective releases anywhere in the tree.

| Scenario | Selected successes | Selected rate | Lower bound | Phase 5 rate | Paired gain, points | Lower gain, points |
|---|---:|---:|---:|---:|---:|---:|
| Nominal | 947,841 | 94.7841% | 94.7235% | 97.6886% | −2.9045 | −2.9568 |
| Degraded | 946,880 | 94.6880% | 94.6269% | 87.3737% | +7.3143 | +7.1892 |
| Severe | 956,699 | 95.6699% | 95.6144% | 70.3654% | +25.3045 | +25.1446 |
| Common failures | 955,441 | 95.5441% | 95.4878% | 70.2431% | +25.3010 | +25.1412 |
| Expensive transfers | 954,089 | 95.4089% | 95.3518% | 95.3565% | +0.0524 | +0.0456 |

The first three scenarios use Phase 5's operating regimes with half reference sharing and 1.5× transport cost. Common failures use severe conditions with full reference sharing and a common shock accounting for 75% of the hot outage probability. Expensive transfers use severe conditions, full reference sharing and 2.7× transport cost. All scenarios include full returns and 2.5-hour clearances.

The protocol allocates 0.05 across 15 one-sided exact binomial limits. Each row requires the lower bound on success to reach 95%. Replacement additionally requires the lower bound on paired gain to exceed zero in every row. Two independent numerical methods checked the limits. The simulation uses synthetic distributions and fresh random draws. External replication, measured calibration and the separate V5 confirmatory study remain open.

## 3. Failure accounting

| Scenario | Short of 50 | Defective release | Both | Repeated release |
|---|---:|---:|---:|---:|
| Nominal | 49,628 | 2,650 | 119 | 562 |
| Degraded | 50,150 | 3,109 | 139 | 653 |
| Severe | 40,005 | 3,338 | 42 | 1,349 |
| Common failures | 39,951 | 4,650 | 42 | 1,981 |
| Expensive transfers | 41,306 | 4,648 | 43 | 1,980 |

Subtract the overlap once to obtain total failed missions. Repeats are a subset of defective releases. The severe environment has fewer missions short of 50 but substantially more repeated releases than the nominal one. As [Phase 2](PHASE2.md) showed, persistent power outages can cluster within missions already lost. A higher joint success rate alone can conceal that concentration of harm.

## 4. What the forecast and standby contributed

A separate diagnostic sample used 100,000 paired missions per scenario. For one hot module, the controller observes 40 prior synthetic readiness tests and estimates the chance of insufficient terminal capacity using (failures + 1)/42. A 5% cutoff means that two or more insufficient tests trigger binary continuation after two successful founding builds. With a cold module, startup takes six hours and consumes 60 kWh per attempt. The primary continues serving the queue. A common outage disables all auxiliary stations.

| Scenario | One hot, no forecast | Add forecast | Add standby only | Add both |
|---|---:|---:|---:|---:|
| Nominal | 97.616% | 97.616% | 97.615% | 97.615% |
| Degraded | 87.202% | 95.119% | 94.204% | 94.770% |
| Severe | 70.307% | 96.027% | 89.300% | 96.010% |
| Common failures | 70.312% | 95.903% | 76.605% | 95.936% |
| Expensive transfers | 95.294% | 95.294% | 95.262% | 95.262% |

In severe conditions, 80,586 of 119,463 attempted starts succeeded across G4–G6. With stronger common failures, only 27,014 of the same number of attempts succeeded. Under degraded conditions, adding standby to forecasting reduced the frequency of binary continuation from 97,273 to 57,718 missions. Standby changed the forecast and hence the branching decision. Its benefit cannot simply be added to the gain from forecasting.

**Next research decision.** One hot module with a 5% forecast cutoff exceeded 95% by point estimate in all five diagnostics. That policy was not the locked winner. Its smallest margin was 0.119 percentage points in degraded conditions. A new preregistered test should prioritize the absolute reliability floor and evaluate that policy on untouched draws, including forecast bias and common-shock uncertainty. Do not reuse these diagnostics as confirmation.

## 5. Replay

Use the [pinned dependencies](requirements.txt) and CPython 3.12.16. From the repository root run

```sh
python3 -B -m unittest discover
python3 -B -m simulator.v6.phase6 check --workers 5
```

The check reproduces selection, all five primary comparisons and the mechanism diagnostics. It verifies the manifest and compares every reported field without rewriting the references. The `select` and `validate` actions print separate JSON records. The frozen selection commit contains no validation results. The [original replay instructions](PAPER.md#5-reproducibility-and-provenance) cover V4 through V6 Phase 5.
