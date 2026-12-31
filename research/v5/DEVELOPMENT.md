# Does one recovery improve on seven protected builds?

**31 December 2026 | Synthetic development run | Decision unresolved**

P6 produced 962,805 joint successes per million trials. P2 produced 961,117. P6 gained **0.1688 percentage points** under one deliberately simplified set of inputs. The model gives P6 access to reserves that P2 also pays for but cannot use. The gain could disappear if spare readiness, transport or verification displaces prevention.

The [frozen study](study.json) still has no registered population scenarios. This separate [development input](development.json) explores a single synthetic case. No calibration data, holdout observations or evaluation seeds were used. The 95% requirement remains unverified for hardware.

The [reserve cost follow-up](RESERVE_COST.md) varies how much early prevention P6 gives up to fund readiness. It adds a separate exact probability check and leaves this original experiment unchanged.

## Results

Each row below applies to A, B and C separately. The designs shared draws. Differences in mass and energy did not cross a feasibility boundary in this scenario, so the three designs do not provide independent replications.

| Policy | Protected builds | Response at G2 | Joint successes / 1,000,000 | Actions started |
|---|---:|---|---:|---:|
| P0 | 4 | Close | 952,321 | 0 |
| P1 | 6 | Close | 960,958 | 0 |
| P2 | 7 | Close | 961,117 | 0 |
| P3 | 4 | Local | 956,959 | 5,527 |
| P4 | 4 | Replace | 952,321 | 0 |
| P5 | 4 | Local or sibling | 961,501 | 10,881 |
| P6 | 7 | Local, sibling or replacement | 962,805 | 2,000 |

**Primary comparison.** Each design had 1,688 P6 wins, zero observed losses and 998,312 ties against P2. An exact one-sided binomial lower limit for P6 success was 96.23218%. Subtracting the upper loss limit from the lower win limit gave a conservative gain of 0.15804 percentage points. The upper loss limit was 5.19 per million even with zero losses observed. These limits cover simulation variation under the given model. They cannot measure uncertainty in assumed inputs.

The structure explains the zero losses. Recovery acts only after a G2 loss has already made 50 survivors impossible for P2. Both policies start with identical reservations and yields. The scenario imposes no additional standby risk. To learn whether P6 can lose to P2, measure and model what the reserve displaces on otherwise successful missions.

**Recovery denominator.** P6 saw 1,998 missions with both G1 successes and exactly one G2 failure. All were detected and attempted. Of these, 1,785 restored verified capacity (89.34%). The remaining 213 failed verification. Later losses and defects reduced the gain to 1,688 missions. Two more actions were spent outside that cohort because the policy could not know about later failures. P4 never restarted because the failures occurred 960 hours after the latest nominal restart time.

| P6 hardware | Mean mass used (kg) | Mean energy used (kWh) | Peak observed (kW) |
|---|---:|---:|---:|
| A | 12,148.44 | 2,232,384.91 | 25 |
| B | 11,543.33 | 2,346,146.21 | 25 |
| C | 11,847.10 | 2,289,037.12 | 25 |

On C, P6 spent an additional 2.54 kg and 492.10 kWh per mission on average compared with P2, including extra descendants. All 21 cells are nondominated when maximizing joint success and minimizing mean mass, energy, elapsed time and repair count. Tied rows remain in the set. Early termination can reduce mean costs, so low spending alone cannot select a policy.

[Machine-readable results](results/paired.json) include the 21 cells, all contrasts, overlapping causes of failure, conditional success given outage survival, resource maxima and worst 5% means. The primary family uses tail probability 0.05/(9 × 1) for three one-sided limits per design. The remaining contrasts are exploratory. P6 minus P5 changes both protection and recovery options.

## What the simulator assumes

- **Timing and ancestry.** Every parent gets one dedicated 25 kW workshop with two disjoint 1,200-hour shifts. No shared upstream supply is assumed. The parent ID identifies the workshop and the slot ID indexes its local shift. An ordinary build occupies 1,080 hours at a uniform nominal load. Its release decision waits until the end of the shift. A late fault can invalidate a completed candidate during that hold. Earlier failures spend mass and energy uniformly up to 1,080 hours, without salvage. The primary draw puts failures at hour 1,080 with immediate detection.
- **Stock.** Every policy reserves 126 lots of 100 kg and 20,000 kWh, plus 126 single-use assigned external kits (1.26 kg). Those kits serve releases and cannot fund a spare. Reported consumption covers the workshops. External assigned stock is reported separately as a reservation. One 10 g kit each in slots 3 and 5 displaces standard material within the identical internal budget for every policy. A closed first sibling can send unused stock to the second in two hours for 1 kWh of dispatch energy. That donor has no future build in its slot. Transport draws 0.5 kW during the wait. The development run assumes zero transit loss.
- **Action.** One opportunity is spent on the first detected G2 failure, even on refusal. Restoring 8, 4 or 2 positions consumes one compatible synthetic kit and the same 215 kWh, 16.4-hour cycle. The restricted plan permits one child for the first 1, 2 or 3 levels respectively. These capacities are synthetic specifications. Real parts lists and performance have not been measured. Replacement uses the unspent original slot allocation with a fresh 1,080-hour build. Each completed attempt consumes its full cost even if verification fails.
- **Checks.** Two five-member checks share a 30 kWh, three-hour allowance within each completed build or repair. The assumed split is 15 kWh and 1.5 hours each. For builds these charges are included in the uniform load, for repairs in the final stage. The paired model injects silent bad releases with probability 0.00005 per slot. Both checks accept those injected defects. Ordinary functional repair failures are withheld. This simplified joint law does not infer false releases from the V4 voter experiment.
- **Draws.** The V5 analytical yields are synthetic first-attempt probabilities. No measured mapping prices protection. Generation outages are independent with probability 0.005 each and stop the mission before the affected generation. The conditional functional success of a G2 repair is 0.9. Failed repairs are never retried. These choices exercise the code and provide no empirical defect bound.
- **Analysis.** Each draw uses SHAKE256 on the ASCII string `v5.0-development/late-failure-1/shake256-be64-v1/731/` followed by the zero-based replicate as an unsigned eight-byte big-endian integer. Read 262 unsigned big-endian 64-bit words. Positions 1–126 index first-attempt failures, 127–252 index silent defects, 253–258 index generation outages and 259–262 index the single recovery draw for slots 3–6. Each slot fixes generation and each block fixes cause, action and attempt. Compare to the integer part of the event probability times 2^64. No branch-dependent random stream is consumed.
- **Computation.** Identical patterns retain their multiplicities. The paired runner caches identical G1 and G2 event histories. Later generations permit no recovery, so fixed-position descendant masks remove lost branches and each reached slot incurs one full debit. The tests compare this shortcut to explicit event replay. It must be revalidated if failure timing, later interventions or cost laws change.

## Challenges and limits

[Challenge results](results/challenges.json) cover all 126 positions at four times, 32 additional G2 delay cases, and all 48 G2 cases repeated with P6. The 584 rows report reachable G6 slots and actual conforming releases. Forced cases include simultaneous G2 failures, a known G1 loss, depot and power outages, reference loss, bad batches and verifier errors. An outage preempts access to the depot in the joint case. Forced events carry no population weight.

Six restart fixtures bracket the three uniform-consumption cutoffs by 0.001 hour. Separate sensitivities check 12 recovery probabilities per capacity, sibling-only availability and 24 stock configurations. The latter use a hypothetical external allocation of zero, one or two 1.30 kg stores. A store funds 130 compatible 10 g kits. Selected kits are prepositioned before the run, displacing standard material. Unstaged kits remain inaccessible. The one- and two-store cases with identical staging differ only in reserved cost. Pool routing, real delivery schedules and depot construction remain open.

The [trace excerpt](results/transfer.json) contains slot 4 events and separate evaluator truth for a C mission. P6 draws from slot 3 after it closes. The repaired branch contributes eight G6 positions. The full mission reaches 56. Decimal ledger values are serialized as strings. Generate the complete trace using the command below.

## Reproduction and review

The code runs offline with the Python standard library. From a clean checkout run these commands in order.

```sh
python3 -B -m unittest discover
python3 -B -m benchmarks
python3 -B -m simulator.v5.replay --workers 4
```

Replay fails on a changed field, shape or numerical mismatch beyond the V4 comparison tolerance. For separate diagnostics use these commands.

```sh
python3 -B -m simulator.v5.challenges --trace
python3 -B -m simulator.v5.paired --trials 1000
python3 -B -m simulator.v5.paired --workers 4 --resume /tmp/v5-development-blocks
```

Short runs are marked incomplete. The resume directory stores completed 25,000-index blocks. Reuse only trusted, unmodified local blocks. The full replay ignores checkpoints.

**Validation record.** Starting branch `41564ce`, frozen baseline `961d159`, mission integration `1cead70`, challenge runner `bfe3de7`, paired engine `f4126ad`. The publication commit adds donor trace fields, accounts for dispatch power, and limits numerical rounding in worst-tail means. In a clean local copy, CPython 3.12.16 and 3.13.5 each passed 129 tests and reproduced all V4 benchmark fields. The full V5 replay on 3.12.16 also checked three frozen file digests. Independent regeneration with five and six workers agreed. A separate beta-quantile cross-check agreed with the reported one-sided limits within 1e-10.

**Outstanding evidence.** Formal replay on CPython 3.14.4 and independent review remain pending. The next experiment needs measured first attempts, transport, correlated fault exposure, an independently justified defect ceiling and the prevention cost displaced by recovery. Freeze scenario weights, uncertainty and implementation before using a separate holdout. Keep the primary comparison unresolved until the protocol's evidence requirements are satisfied.
