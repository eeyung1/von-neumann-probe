# Phase 15 · Recovering a workshop outage and funding the return trip

**All five simultaneous lower bounds cleared 95% in the modeled primary design.** We allowed one paid, one-hour restart with 99% conditional success. For expensive transfers only, the carrier returns at 5 kW over 54.675 hours at G3 and G6. Degraded conditions set the smallest lower bound at **95.0962%**. The existing transfer route with the same restart also passed, with only 0.0191 percentage points of margin in expensive transfers.

[Plan](plan.json) · [Counts, moves and decisions](results.json) · [Independent audit](audit.py) · [Simulator](../../../simulator/v6/phase15) · [Tests](../../../tests/v6/test_phase15.py)

## Matched scenario results

The target remains at least 50 conforming G6 terminals by hour 14,400 and zero defective releases at any generation. The comparison column uses the original carrier and permanent workshop loss on these same fresh missions. The three right columns describe the primary design.

| Scenario | Original lower bound | Joint estimate | Lower bound | Upper bound |
|---|---:|---:|---:|---:|
| Nominal | 94.8046% | 95.3485% | 95.2743% | 95.4218% |
| Degraded | 94.6273% | 95.1707% | 95.0962% | 95.2445% |
| Severe | 95.6355% | 96.1759% | 96.1094% | 96.2416% |
| Common | 95.5146% | 96.0554% | 95.9879% | 96.1221% |
| Expensive transfers | 94.5506% | 95.5600% | 95.4885% | 95.6308% |

The original design passed two scenarios. The restart alone passed five at 99% recovery, but only four at 90%. With the revised G3 and G6 return, all five passed even at 90% recovery with a 20-hour restart. That sensitivity case had a minimum lower bound of 95.0528%. Each result is conditional on the stated assumptions.

## Which transfers help?

The following results are for expensive transfers. All columns except the last use the same one-hour restart with 99% recovery. The final column removes recovery while retaining the specified route.

| Return schedule | Joint estimate | Lower bound | Lower bound with permanent loss |
|---|---:|---:|---:|
| Original | 95.0941% | 95.0191% | 94.5506% |
| G3 only, 5 kW | 95.5366% | 95.4649% | 94.9942% |
| G6 only, 5 kW | 95.0941% | 95.0191% | 94.5506% |
| G3 and G6, 5 kW | 95.5600% | 95.4885% | 95.0177% |
| G3 and G6, 7 kW | 95.5762% | 95.5048% | 95.0339% |

G3 is the first place to intervene. In the no-shock stratum with two regular clearance stations, changing G6 alone reassigned 20,666 jobs with zero extra successful missions. G3 alone rescued 4,447 missions per million. Changing both rescued 4,682 with zero paired losses in this cell. These are matched counts within one clearance mode. The table incorporates all four modes and outage uncertainty.

The primary design gains 0.4659 percentage points over recovery alone in expensive transfers. Even subtracting the original route's upper endpoint from the new lower endpoint gives a gain of at least 0.3200 percentage points. The faster return had a slightly higher estimate, with only 0.54 kWh left per moved slot. The slower option leaves 10.665 kWh. The data do not establish that the faster schedule is superior.

## Resource ledger

- **Founder.** Keep the [Phase 14](../phase14/README.md) one-time 66.54 kWh balance, two prepaid emergency clearance modules, 50 g total isolation allowance and 100 kg limit. The two production reserves cost 4 kWh each after G1. An ordinary attempt costs 2 kWh. All activation attempts are charged including failures. Reserving 500 Wh once leaves the same 33 whole cost units. Maximum combined use was 66.50 kWh, leaving 40 Wh. No new hardware mass is available.
- **Restart.** One control reset uses 0.5 kW for one hour or 0.025 kW for 20 hours. Work pauses during the reset. A failed attempt costs the same and ends the mission. Another shock also ends the mission. The model assumes restart restores existing equipment without extra repair parts. It cannot restore an unrelated generation power failure, a retired line, or a failed activation.
- **Transferred build.** Charge the existing destination slot, separately from the founder. At scale 2.7 the 97.7 kg build plus 1.755 kg transfer totals 99.455 kg. Reserve 18,893.46 kWh for the build, 810 kWh outbound at 20 kW and 12.5 kWh for clearance even at G3. The return may use at most 284.04 kWh. The original 10 kW × 40.5 h would total 20,120.96 kWh and is denied. The 5 kW × 54.675 h return totals 19,989.335 kWh. The 7 kW × 40.5 h return totals 19,999.46 kWh. Neither option shortens the outbound trip or skips the return.
- **Time.** A single carrier serializes transfers and completes the return before reuse. G3 carries lateness into later queues. G6 makes its decision at hour 500 and requires a full round trip by the second shift. Downstream queues start after reset, including emergency startup. The maximum reset fits the early shift slack. Binary paths have no transfers. Even 20 h plus 32 serial clearances at 2.5 h each fit the binary 114.5 h slack, so their outcomes can be reused across schedules.

The power and duration pairs are engineering targets. They assume a lower-energy return is possible with the existing carrier. The per-slot ledger does not establish a power supply for the entire distributed fleet. No measured return trajectory, restart reliability, repair-time distribution or site infrastructure is claimed.

## Outage calculation and uncertainty

Retain Phase 14's 99.5% ordinary and reserve activation success, zero extra activation delay and 99% line retention. Each of five boundaries has an independent workshop shock probability f = 0.001. Let r be the probability a first shock is recoverable within the specified downtime. Permanent faults count among the unsuccessful restarts. For each terminal clearance mode the joint success probability is

**(1 − f)⁵ C₀ + 5 f (1 − f)⁴ r C₁.**

C₀ is conditional on no shock. C₁ is conditional on exactly one shock and a successful restart. We sample its boundary uniformly among G2–G6. The missing probability covers a failed restart or multiple shocks. This model assumes the boundary hazard and recovery chance are independent of workload, build quality and terminal outages.

Seed 61501 generates 1,000,000 matched mission draws per scenario in blocks of 2,500. Each is evaluated without a shock and under both restart durations. The same draws are reused across routes, recoverability values and service modes. Do not pool them as independent trials. The [study](../../../simulator/v6/phase15/study.py) mixes the conditional rates within each mode **before** minimizing over the Phase 10 outage distributions. It uses one-sided Clopper–Pearson tails of 0.05/216 for two endpoints × four modes × three timing strata × nine scenario/route combinations. The resulting bounds cover the full recovery sensitivity sweep because every mixture uses the same nonnegative weights on simultaneously bounded inputs.

The [audit](audit.py) recomputes the endpoints using beta quantiles and linear programming. It also finds the first recovery probability where the lower bound reaches 95%. With the original transfer route the one-hour calculation requires about 94.97% recovery in expensive transfers. With the 5 kW G3 and G6 return, degraded conditions govern at about 78.68% for one hour and 78.82% for 20 hours. These are model sensitivities. Independent validation should stress common causes that could make restart least likely precisely when a workshop is needed.

## Reproduce

Run from the repository root with Python 3.12 and the [pinned dependencies](../requirements.txt).

```sh
python3 -B -m unittest tests.v6.test_phase15
OPENBLAS_NUM_THREADS=1 python3 -B -m simulator.v6.phase15 check --workers 6
python3 -B -m research.v6.phase15.audit
```

The replay uses only Phase 15 draws. The earlier confirmation evidence remains unchanged.
