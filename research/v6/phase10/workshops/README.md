# What must replicate for V6 to reach 50 probes?

**The six-generation simulation assumes parallel workshops.** It measures reliability conditional on that capacity. A single serial production line cannot meet the target, and V6 has no verified process for building new lines. A fixed facility could contain many lines. Sustained exponential output requires expanding throughput, which could be built jointly by several probes.

[Stochastic capacity and extinction](STOCHASTIC.md) · [Cooperative growth and commissioning delays](GROWTH.md) · [Calculation](accounting.py) · [Results](results.json) · [Tests](../../../../tests/v6/test_phase10_workshops.py) · [Parent schedule](../../../../simulator/v6/adaptive.py) · [Power audit](../isolation/SHARED.md)

## Lower bound for 50 conforming terminals

After G1 each parent can produce at most two children, including [G3 rerouting](../../../../simulator/v6/routing.py) and terminal reassignment. Starting with 50 distinct G6 probes and rounding up after each division by two gives a necessary ancestry. The fleet starts with a single founder and no prebuilt descendants.

| Generation | G1 | G2 | G3 | G4 | G5 | G6 |
|---|---:|---:|---:|---:|---:|---:|
| Successful builds needed at minimum | 2 | 4 | 7 | 13 | 25 | 50 |
| Binary scheduled builds | 2 | 4 | 8 | 16 | 32 | 64 |
| Flexible scheduled builds | 3 | 6 | 8 | 16 | 32 | 61 |
| Binary parent lines at full participation | 1 | 2 | 4 | 8 | 16 | 32 |
| Flexible parent lines at full participation | 1 | 3 | 6 | 8 | 16 | 32 |

The lower bound totals **101 successful builds**. We ignore failed attempts, clearance, transfers, extraction, storage losses and infrastructure construction. We also allow the third verifier to be bypassed throughout, using 1,082 h and 18,858.46 kWh per build. These optimistic constraints are necessary, with no guarantee of a schedule.

- A serial line can complete at most floor(14,400 / 1,082) = **13 builds**. The ancestry bound then allows at most five G6 terminals, even before enforcing generation deadlines.
- A single fleet-wide 25 kW source operating throughout delivers at most **360,000 kWh** without imported energy. That buys at most 19 builds or eight G6 terminals by ancestry, even with ideal buffering. The target needs **1,904,704.46 kWh** for builds alone, averaging **132.27 kW**.
- G6 alone needs 50 × 18,858.46 kWh within at most 2,400 h on the binary schedule or 2,215.38 h on the flexible schedule. This means at least **392.88 or 425.62 kW** of average delivered build power respectively. A single unbuffered 25 kW supply could power at most three or two of those builds. Duty cycling can shift demand only if energy and time are available.

The fleet-wide 25 kW case is a counterfactual. The simulator checks workshop loads against a [25 kW ceiling](../../../../simulator/v6/design.py). A site with its own supply can satisfy a local check while the combined fleet draws much more. The [two clearance modules](../isolation/SUPPLY.md) serve workshops and cannot replace the fabrication lines.

## Seed inventory and local feedstock

Let W₀ include all initial fabrication, extraction, generation and distribution infrastructure. Let F be initial usable stock and P any separately carried probes. Seed mass is W₀ + F + P with no overlap. Writing F = 100k kg assumes k full allocations of **stock**. The simulator sets a 100 kg per-slot cap. A finished probe's mass and the amount of stock delivered must be specified separately.

For additional net build material B, n new reusable production lines of incremental mass w and extraction yield η, the simplified ledger is

- Demand D = B + nw.
- Raw extraction X = max(0, D − F) / η.
- Waste = (1 − η)X. Unused stock = max(0, F − D).
- F + X = D + waste + unused stock.

This identity assumes existing infrastructure stays intact. Charge other losses and exports explicitly. If a line is already in the probe bill of materials, remove that overlap from w. Shared generation and distribution must be charged once at their actual capacity. The inequality “extracted ≥ produced” alone misses initial stock, residual inventory and processing losses.

For a full 126-slot reservation with all three verifier banks, charge 100 kg and 19,933.46 kWh for the founder slot including the 50 g isolation allowance. Charge 97.7 kg and 18,893.46 kWh for each of the remaining 125 slots. The totals are **12,312.5 kg and 2,381,615.96 kWh**. These are accounting reservations before any new infrastructure, transfers or extraction costs. They are neither launch mass nor measured consumption.

For illustration only, treating the reserved mass as net demand, with 100 kg usable stock, no new line mass and 90% recovery, requires 13,569.44 kg of raw input and produces 1,356.94 kg of waste. The model contains no evidence for that recovery rate, feedstock composition or processing throughput.

## Three distinct ways to provide capacity

1. **Preinstall parallel lines.** A fixed facility with 32 usable lines can cover the scheduled parent counts in this finite horizon under ideal sharing. Charge all 32 and their supporting plant to the seed or an identified external site. With fixed throughput, cumulative output is at most linear in elapsed time.
2. **Reuse and expand.** Start with one line and keep it available. Full participation requires another 31 by G6 under perfect reuse. This is an optimistic lower bound for the full schedule. Sites may be too far apart for reuse. Meeting the smaller 50-probe target requires at least 25 productive G5 parents.
3. **Give every producing parent a dedicated line.** With no reuse, charge 62 new lines in the binary case or 65 in the flexible case through G5. If every G6 terminal must also be a self-sufficient producer, add 64 or 61 respectively. Both schedules then require 126 additional lines including terminal capability.

### Can prior slot allowances fund expansion?

As a separate test, pool all unused material and energy from earlier generations. Assume full ABC reservations, one initial line, perfect reuse, no other costs and equal incremental requirements per added line. Freeze the 100 kg and 20,000 kWh per-slot caps. For each generation divide the cumulative prior slack by the number of extra lines already needed. The tightest requirement occurs **before G2**.

| Schedule | New lines needed by G2 | Prior mass slack | Prior energy slack | Maximum per added line |
|---|---:|---:|---:|---:|
| Binary | 1 | 2.30 kg | 1,173.08 kWh | 2.30 kg and 1,173.08 kWh |
| Flexible | 2 | 4.60 kg | 2,279.62 kWh | 2.30 kg and 1,139.81 kWh |

These are optimistic ceilings under the specified accounting rule. The simulation does not bank unused allocations this way. A separate infrastructure stream could exceed them if its inputs, energy, assembly time and failure modes are modeled independently. Nothing here demonstrates completion or commissioning before the next shift.

## Decision and verification

The [original five passes](../README.md) remain conditional on the simulated resources. To test autonomous growth, specify which equipment is already inside a build, how new lines are powered and commissioned, how material moves between sites and whether G6 probes must themselves reproduce. Track quantities and deadlines by generation before running any new reliability experiment.

Run from the repository root with the [V6 dependencies](../../requirements.txt). Both checks are deterministic and use no confirmation draws.

```sh
python3 -B -m research.v6.phase10.workshops.accounting --check
python3 -B -m unittest tests.v6.test_phase10_workshops
```
