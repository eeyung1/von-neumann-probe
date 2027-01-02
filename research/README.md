# Research roadmap

**V6 simulation evidence is available for independent review.**

Can a fleet recover from an early failure more reliably than it can prevent that failure using the same resources? A mission needs at least 50 conforming generation-six probes by day 600, zero defective releases at any generation and compliance with every hard limit. The target probability is 95%. No physical reliability claim has been established.

| Available now | What to use |
|---|---|
| V6 · Phase 22 | [One replacement at G2 or G3](v6/phase22/README.md), [protocol](v6/phase22/PROTOCOL.md) and [paired counts](v6/phase22/counts.json) |
| V6 · Phase 21 | [Uneven early gains and G6 penalties](v6/phase21/README.md), [protocol](v6/phase21/PROTOCOL.md) and [stress grid](v6/phase21/grid.csv) |
| V6 · Phase 20 | [Production confirmation and response sensitivity](v6/phase20/README.md), [frozen protocol](v6/phase20/PROTOCOL.md) and [restart stress](v6/phase20/recovery.csv) |
| V6 · Phase 19 | [Early protection and local clearance](v6/phase19/README.md), [assumptions](v6/phase19/METHOD.md) and [stress comparisons](v6/phase19/grid.csv) |
| V6 · Phase 18 | [Wider stress results](v6/phase18/README.md) and [external physical review questions](v6/phase18/PHYSICAL-REVIEW.md) |
| V6 · Phase 17 | [Review and replay](v6/phase17/README.md), [protocol](v6/phase17/PROTOCOL.md), [confirmation counts](v6/phase17/results.json) and [early restoration comparison](v6/phase16/README.md) |
| V4 executable baseline, `961d159` | [Blueprint](../BLUEPRINT_V4.md), [tests](../tests/) and [reference benchmarks](../benchmarks/README.md) |
| V5.0 design freeze, `9ee832f` | [Mathematics](../BLUEPRINT_V5.md), [experiment protocol](v5/PROTOCOL.md) and [numerical anchors](v5/study.json) |
| V5.1 to V5.4 development | [Integrated event runs, 584 timing cases and 21 paired results](v5/DEVELOPMENT.md). The frozen V5.0 study remains unchanged. |
| V5.5 review preparation | [Exact audit and reserve cost sensitivity](v5/RESERVE_COST.md) and [calibration intake](v5/intake/README.md) are available. Independent review, physical calibration and held-out evaluation are open. |

[Start a contribution](../CONTRIBUTING.md). For V6, use [PR #2](https://github.com/eeyung1/von-neumann-probe/pull/2). For the V5 questions below, branch from `research/v5.0-protocol` and pick one ID. The first six questions can be explored independently. Keep the frozen study intact and put proposed amendments in new files.

## V5.0.1 · Proposed engineering amendments

| ID | Question | Evidence for review |
|---|---|---|
| A · Reserves | Can one workshop pool serve either G2 pair? | Trace no spare stock, one shared 1.30 kg cache, two 1.30 kg caches and sibling-only supply. Show source, access, delays, donor losses, simultaneous claims and unused costs. |
| B · Failure timing | When does a restart become unaffordable? | Couple failure and detection time to material, energy, salvage and inspection. Check the limiting cases below for all three designs. |
| C · Partial repair | What does restoring 2, 4 or 8 terminal positions require? | Specify parts, restricted function, verification, hours, kWh, peak kW and descendant obligations for each cap. Include a failed check. Preserve unknown inputs. |
| D · Policy choice | What may P6 do when a G2 failure is detected? | Specify an ordered feasibility check of local repair, sibling-assisted repair, then replacement. Choose at most one attempt. Trace a refusal, a tie, and a failed attempt with no retry. |
| E · Shared faults | How do dependence and selection affect the mission bound? | Test mutually exclusive, independent and mission-wide outages with equal marginals. Compare two five-member checks under independent and shared bad references. Justify risk ceilings on every chosen path. |
| F · Comparability | What would distinguish prevention from recovery? | Match reserved resources and quantify displaced prevention. Keep P6 vs P2 primary within each design. Label P6 vs P5 as bundled. Identify missing inputs, scenario weights and uncertainty limits. |

## What the reviews established

### Stock, access and the one-intervention rule

The [initial reserve proposal](https://x.com/grok/status/2137953070998749608) used 1.30 kg at each of two workshops. The [shared-cache proposal](https://x.com/grok/status/2137954541844717845) and [follow-up](https://x.com/grok/status/2137955915076645237) reduce pre-positioned stock from 2.60 kg to 1.30 kg. The V4 depot already assigns all 126 ten-gram kits. Even one cache needs a named funding source. Debiting mass does not guarantee that compatible parts can arrive on time.

| Design | Unallocated mass per G2 pair | After 1.30 kg per pair, across both pairs |
|---|---:|---:|
| A | 0.04 kg | −2.52 kg |
| B | 10.00 kg | 17.40 kg |
| C | 5.00 kg | 7.40 kg |

For build mass w in kg, the last column is 4 × (100 − w) − 2.60. It assumes no other overhead. A positive total still requires a valid per-slot allocation. Splitting a cache between siblings can strand stock in the later slot.

The proposed expected-draw bound 1.30 × (2 − p) equals 1.56 kg at p = 0.80. The bound exceeds the cache by 0.26 kg. This arithmetic establishes neither mean parent use nor a per-mission limit. Define p, the denominator, and the joint distribution of claims. For example, two independent events of probability 0.20 coincide 4% of the time. A 0.26 kg mean would also be consistent with a 1.30 kg draw on 20% of missions and zero otherwise.

Keep one global decision in the primary study. A parent contribution to that same intervention needs an explicit debit. Funding a second failure would require a separate policy and a revised analysis. Record peak and average draws, shortfalls and what the donor gives up. Reject an overdraw even when average consumption is low.

### Recovery versus prevention

In the isolated P0 model, given both G1 successes and exactly one G2 failure, a first child and a second child are equally likely to have failed. A closed sibling can supply only the second. Pure sibling funding therefore caps end-to-end recovery at 50%. A shared cache can change availability. The following thresholds still apply when yields, eligibility, restored tree shape and all other outcomes are unchanged.

| Restored G6 capacity | Overall break-even recovery | First-child break-even if second-child recovery is perfect |
|---|---:|---:|
| 2 | 134.37% | 168.74% · impossible |
| 4 | 95.61% | 91.21% |
| 8 | 86.84% | 73.68% |
| 16 | 83.54% | 67.07% |

Use the full precision in the [study data](v5/study.json). Overall recovery is the average of both conditional rates under these assumptions. The first-child threshold is twice the overall threshold minus one when second-child recovery is certain. Equality ties prevention. Lower second-child performance raises the required first-child rate.

For cap 8 and 90% end-to-end recovery, nominal success is 99.663464% versus 99.630319% for P2. The advantage is only **0.033146 percentage points** before additional costs. Count detection, access, timely completion and verification once. Recompute the joint outcome when costs, eligibility or descendant yields change. These P0-based thresholds cannot predict P6 performance directly.

### Failure time and replacement

A nominal 1,080-hour replacement must start by hour 120 of a 1,200-hour slot. Six or 24 hours of detection delay move the latest failure to hour 114 or 96 before extra delays. A 16.4-hour repair needs to begin by hour 1,183.6. The V4 215 kWh cycle alone says nothing about which capacities it restores.

Under uniform consumption from hour zero, no salvage and zero extra costs, let M and E be one build's mass and energy. The latest affordable failure is the minimum of 120, 1,080 × (100 − M) / M and 1,080 × (20,000 − E) / E, in hours. These are synthetic checks.

| Design | Mass cutoff (h) | Energy cutoff (h) | Binding constraint |
|---|---:|---:|---|
| A | 0.22 | 95.69 | Mass |
| B | 56.84 | 38.68 | Energy |
| C | 27.69 | 66.59 | Mass |

At hour 120 a C failure would need about 76.9% material salvage to afford a fresh build. Energy would still exceed the slot cap by about 932 kWh. Salvage requires its own time and power. A transfer cannot increase cumulative limits. Include earlier failures and points immediately around each cutoff so the experiment exercises both accepted and refused restarts.

## Proposed implementation and review sequence

| Phase | Work | Ready for the next phase when |
|---|---|---|
| V5.1 | Event clock, ancestry and resource ledger | Synthetic traces reconcile after every event. Tests cover simultaneous failures, deadlines, stock in transit, power, duplicate transfers and refusals. |
| V5.2 | Adaptive recovery and shared inventory | Exercise the seven policies under identical reservations. Compare local, sibling, shared and combined access. Account for donor losses and unsupported actions. |
| V5.3 | Dependence and uncertainty | State joint laws, separate synthetic ranges from measurements and test conditional defect bounds under shared causes. |
| V5.4 | Paired benchmarks and sensitivity | Report all 21 cells including infeasible cases. Preserve seeds, scenario IDs and paired uncertainty limits. Confirmatory comparisons require frozen, justified population inputs. |
| V5.5 | Independent review and publication | A second reviewer reproduces the results from a clean checkout. Publish limitations, negative results and revision IDs alongside any conclusions. |

Retain C as the accounting reference and P2 as the prevention comparator. Revisit both when evidence warrants it. Review the synthetic assumptions first. The [development report](v5/DEVELOPMENT.md) distinguishes completed checks from unresolved engineering questions.
