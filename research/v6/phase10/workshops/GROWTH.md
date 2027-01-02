# Must every child build a private workshop?

**No.** If existing lines remain usable, two children can jointly provision one additional line. One retained line plus one new line doubles capacity. This is an accounting counterexample under ideal assumptions. No evidence yet shows how two probes could build, power and commission that line in time.

[Model](growth.py) · [Outputs](growth.json) · [Independent forward check](../../../../tests/v6/test_phase10_growth.py) · [Mass and energy ledger](README.md)

## Define the multiplier

Let W(g) count operational production lines at the start of generation g. For W(g) > 0 define ρ(g) = W(g+1)/W(g). If fraction s survives and a new lines are commissioned per current line, ρ = s + a. Count only operating lines and assume constant output per line and equal period duration.

- A fixed number of fixed-throughput lines gives at most linear cumulative output.
- A constant ρ > 1 gives exponential capacity growth. A constant ρ of at least 2 keeps up with indefinitely doubling demand from a matched initial capacity. A temporary surplus can absorb slower growth over a finite horizon.
- At s = 1, doubling requires one addition per line. If ρ instead denotes **new** lines per old line, that threshold is 1. At s = 0, two new lines are required to double.
- With varying multipliers the product determines cumulative growth. For finite deadlines check each generation. The flexible V6 schedule initially needs three parent lines after one founder, even though later demand grows more slowly.

## Two constructive examples

Assume each operating line produces two children per period. Every k fresh children can collectively supply one new line by the next period. Retain the parents' lines and discard unused contributions in this example. Then W(g+1) = W(g) + floor(2W(g)/k).

| Initial lines | Contributors k | Operational lines over six periods |
|---:|---:|---|
| 1 | 2 | 1, 2, 4, 8, 16, 32 |
| 2 | 4 | 2, 3, 4, 6, 9, 13 |
| 1 | 4 | 1, 1, 1, 1, 1, 1 |

For k = 4 and integer W ≥ 2, W/3 ≤ floor(W/2) ≤ W/2. Capacity therefore grows by a factor between 4/3 and 3/2 indefinitely given sufficient resources. That is exponential growth below doubling. Starting with one line stalls this particular no-carry policy. The recurrence describes capacity only. Building infrastructure must not silently displace the assumed child output.

## Minimum initial capacity for the actual V6 schedules

Here we switch to the fixed [parent assignments](accounting.py) and permit pooling contributions across generations. Each scheduled build succeeds and contributes once. Contributors remain available as parents. Initial lines are separately supplied, old lines stay usable and each addition can serve any eligible parent. We hold the V6 build counts fixed, so extra initial lines cannot make unscheduled children.

Let D(g) be scheduled parent lines and P(g) the number of builds completed **before** g. For lag d, contributions from generation j first produce capacity at j + 1 + d. The maximum cumulative additions by g equal A(g) = floor(P(g − d)/k), with zero for unavailable history. Every generation needs S + A(g) ≥ D(g). Building additions as early as possible achieves the exact count-only minimum S = max over g of D(g) − A(g). The forward check independently accumulates contributions, spends them, queues additions and verifies both S and S − 1.

| Children per new line | Binary, next generation | Binary, one extra generation | Flexible, next generation | Flexible, one extra generation |
|---:|---:|---:|---:|---:|
| 2 | **1** | **17** | **2** | **16** |
| 3 | 12 | 22 | 11 | 21 |
| 4 | 17 | 25 | 16 | 24 |

For example, at G6 with one extra generation of delay, only G1 through G4 outputs are available. Binary has 30 eligible contributors and flexible has 33. These finance 15 and 16 lines respectively for k = 2. Both need 32 lines at G6. These are minima for full scheduled participation under these assumptions. They do not minimize infrastructure for the smaller 50-terminal success event.

## Resource and timing limits

An optional screen further limits cumulative additions by floor(eligible pooled kg / kg per line) and floor(eligible pooled kWh / kWh per line). All three limits apply together. We use the [prior-slot slack](README.md) after reserving full ABC verification and founder equipment. Pooling is hypothetical. Initial lines, material processing and energy supplies must be funded separately.

For binary k = 2, next-generation availability and one seed line, the first new line can use at most **2.30 kg and 1,173.08 kWh**. Increasing either by one gram or one kWh forces a second seed line under this rule. These ceilings are not measured equipment specifications.

If assembly must wait for the last G1 child, the remaining time in its shift is 114.5 h for binary and 22.19 h for flexible with ABC. Even granting an otherwise idle 25 kW supply, that leaves at most 2,862.5 and 554.81 kWh respectively in those intervals. Previously banked energy cannot by itself establish that a line can be commissioned at the required power. A physical test needs an assembly sequence, storage and delivery limits, and commissioning failure data.

The **1.905 GWh** lower bound is build energy for the 50-terminal ancestry. Feedstock supplies material. Any local energy conversion requires its own source, efficiency and delivery schedule. Changing the duty cycle cannot eliminate the cumulative energy requirement. No new mission draws were made and no reliability credit is assigned to shared construction.

## Reproduce

Run from the repository root with [V6 dependencies](../../requirements.txt).

```sh
python3 -B -m research.v6.phase10.workshops.growth --check
python3 -B -m unittest tests.v6.test_phase10_growth
```
