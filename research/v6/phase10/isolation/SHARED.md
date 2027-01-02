# How much shared power loss can the design tolerate?

**An additional blackout that prevents all clearance can exhaust the pair model's margin at 0.089452% per mission.** The earlier 4.768961% limit applies to a different event, loss of both emergency paths conditional on demand and a live controller. The 25 kW supply is a modeled ceiling. The simulation has no verified power plant of that rating inside the founder mass budget.

[Calculation](shared.py) · [Numerical results](shared.json) · [Tests](../../../../tests/v6/test_phase10_shared.py) · [Energy ledger](SUPPLY.md)

## Joint outage limits

Let c cap an additional event that disables both emergency paths within each demand state, conditional on a live controller. Reuse the [pair calculation](ENGINEERING.md) with pre-event path readiness at least 0.977. Let L(c) denote the smallest simultaneous lower bound across all five scenarios.

Separately let b be the mission probability of a new supply failure that prevents **all** clearance and guarantees mission failure. Under arbitrary association with otherwise successful missions the new lower bound is max(0, L(c) − b). Under independence it is L(c) × (1 − b). Solving for 95% gives the following limits, rounded for display.

| Emergency-only c | L(c) | Maximum b, arbitrary association | Maximum b, independent |
|---:|---:|---:|---:|
| 0% | 95.089452% | 0.089452% | 0.094071% |
| 1% | 95.070695% | 0.070695% | 0.074360% |
| 4% | 95.014423% | 0.014423% | 0.015180% |
| 4.77% | 94.999981% | Already below target | Already below target |

With c = 0 and **b = 4.77%**, the lower bound becomes **90.319452%** under arbitrary association and **90.553685%** under independence. These are probabilities for defined events. A brief recoverable interruption need not cause mission loss. Determine which loads fail, how long they remain unavailable and how recovery affects the deadline. Exclude events already represented by path, controller or regular outage parameters.

## Direct delivery and the old energy deficit

At 90% efficiency, a dedicated 25 kW input delivers 22.5 kW. The two starts require 20 kW continuously for six hours. Replacing the earlier 1.389 kW supply from the outset avoids its 31.67 kWh shortfall. No recharge is needed to cover that old shortfall.

A **separate** 31.67 kWh recharge would take 1.41 h only with the whole output available. During startup, the 2.5 kW surplus provides just 15 kWh. If both modules then draw 10 kW combined for clearance, the remaining 16.67 kWh takes 1.33 h, finishing at hour 7.33. This illustrative calculation assumes ideal charging, adequate capacity, no competing loads and no source interruptions. It grants no additional energy allocation.

## Modular generation and storage

The two modules plus 50 g **total** isolation already use the 100 kg founder allocation. At the proposed 0.5 kWh/kg, even 10 kWh **total** adds 20 kg in cells. The table charges storage in addition to the original modules, assumes initially full buffers, and excludes new generator and packaging mass. The source must cover the six-hour startup and back-to-back full service with 90% delivery efficiency.

| Total usable storage | Founder mass with cells | Minimum constant source | Online 2 kW units |
|---:|---:|---:|---:|
| 0 kWh | 100 kg | 22.22 kW | 12 |
| 10 kWh | 120 kg | 20.37 kW | 11 |
| 20 kWh | 140 kg | 18.52 kW | 10 |
| 40 kWh | 180 kg | 14.81 kW | 8 |

With two 2 kW units, delivered power reaches just 3.6 kW. Full service needs at least 520 − 46 × 3.6 = **354.4 kWh** of initially charged storage, including the startup requirement. Short bursts alone cannot cover that energy.

For scale, [NASA/TM-2015-218460, Table I](https://ntrs.nasa.gov/api/citations/20150011642/downloads/20150011642.pdf#page=9) lists system masses of 406 kg for 1 kWe and 1,544 kg for 10 kWe. Those specific concepts exceed the entire founder cap individually. The table does not specify a 25 kWe system.

## Illustrative redundancy calculation

With no buffer or concurrent load, the required online count for units rated u kW is ceil(20 / (0.9 × u)). Assume independent 1% unavailability per unit over the operating window solely to illustrate sizing. For n installed units and k required, the probability of insufficient capacity is P(Binomial(n, 0.01) > n − k). Cap delivered input at 25 kW even with spare units installed.

| Unit output | Required online | First installed count clearing the conservative test | Probability of insufficient capacity |
|---:|---:|---:|---:|
| 1 kW | 23 | 26 | 0.012536% |
| 2 kW | 12 | 14 | 0.033514% |

This conservative screen counts every insufficient-capacity event as fatal, uses c = 0 and subtracts that probability from the pair lower bound. It assumes no other added losses. It cannot establish actual unit reliability, independence, mass feasibility or the impact of shared conversion and distribution. The counts size hypothetical sources only. A physical proposal needs an identified supply, its mass boundary and simultaneous load traces before it can claim five passes.

## Verify from existing counts

With the [V6 dependencies](../../requirements.txt) installed, run from the repository root

```sh
python3 -B -m research.v6.phase10.isolation.shared --check
python3 -B -m unittest tests.v6.test_phase10_shared
```
