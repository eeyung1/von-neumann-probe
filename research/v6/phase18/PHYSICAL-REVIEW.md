# V6 external physical review brief

**Status remains open.** The repository contains simulation evidence and resource assumptions. No independent hardware report or measured V6 fault histories were found. The [Phase 18 results](README.md) concern a fleet operating at equipped sites. They do not demonstrate autonomous reproduction of that infrastructure.

## Review questions and required records

| Question | Current modeled limit | Evidence to evaluate |
|---|---|---|
| Which infrastructure exists before launch? | One funded line, two dormant reserves and additional lines available for activation. At least 25 productive parent lines needed in G6. | Inventory and weigh initial workshops, spares, generators, storage and feedstock separately. Identify every line built in situ, including commissioning time, failures and source of materials. |
| Does the assembled founder fit? | 99.95 kg plus 50 g total isolation. Zero mass margin. At most 66.50 of 66.54 kWh spent on activation and reset. | Weigh both assembled paths, wiring, mounts, protection, sensing and checkpoint hardware with tolerances. Reconcile storage and source mass. Account for every retry and unsuccessful attempt. |
| Can the fleet meet the load schedule? | Even optimistic ancestry needs 101 successful builds and 1,904,704.46 kWh, averaging 132.27 kW. A single 25 kW supply allows at most eight terminals under those assumptions. | Time-stamped concurrent generation and load traces by site, including startup, clearance, return, extraction, storage losses and distribution. Identify shared buses, controllers and thermal protection. |
| Are failures isolated? | Each boundary has 0.1% shock risk in the reference case. Clearance service depends on d, λ and q. | Record all opportunities by generation and common-cause group. Include consecutive shocks, controller state, both station states, both emergency starts and failed requests. Estimate conditional probabilities after prior shocks and during dual outages. |
| Is restart credible under demand? | One 500 Wh reset, 99% successful within one hour. A second shock ends production. | Record onset, detection, rollback, checkpoint integrity, return to service, energy and peak power, including permanent failures, censored downtime and simultaneous loads. Separate software reset from component replacement. |
| Can each reassigned load return? | Expensive route reserves 99.455 kg and 19,989.335 kWh per moved slot including clearance. Full return uses 273.375 kWh over 54.675 h. | Validate the actual outbound and inbound trajectories, payload, transfer mechanism, queue history, propulsion, turnaround and reserves. The slower return is an assumed power/time combination. |
| Can the fleet replenish itself? | Extraction, usable yield and construction of the workshops lack measured distributions. | Close mass and energy balances by generation. Track raw input, usable output, scrap, stock, replacements, extraction throughput and repair lead times. Include distribution tails and failure-to-repair outcomes. |

## What the reviewer should return

For each row give the hardware revision, operating envelope, source records, uncertainty, shared dependencies and a verdict of supported, contradicted or unresolved. Identify which measured ranges should replace the stress inputs. Flag missing observations and establish the unit of independence before fitting. Keep sites or batches for independent evaluation separate from calibration.

For scale only, with independent identical Bernoulli opportunities and zero failures, a single one-sided 95% upper limit of 0.001 requires at least 2,995 opportunities. A 0.01 limit requires 299. These are illustrative single-parameter calculations. Clustering, conditional demand, censoring and multiple claims need their own sampling plan. A zero-failure sample cannot identify the probability of another shock given a previous shock.

The [audit](audit.py) recomputes the budget and sampling examples. See the [infrastructure accounting](../phase10/workshops/README.md), [isolation assessment](../phase10/isolation/ENGINEERING.md) and [power analysis](../phase10/isolation/SHARED.md). Keep the simulation review, hardware validation and autonomous-replication claims separate.
