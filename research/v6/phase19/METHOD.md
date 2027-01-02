# Phase 19 · Design and evaluation

## Fixed resources

We kept the [Phase 15 schedule](../phase15/README.md), including the lower-power full return in expensive transfers, one 500 Wh workshop restart, selective third child, two reserve lines, five-voter banks and 14,400-hour deadline. The clearance modules each retain the 16-workshop cap, 6-hour start, 10 kW startup and 300 kWh allocation. The 100 kg founder already uses the last 50 g for isolation. The proposal assumes the installed controllers can run the local start logic without added hardware.

The [engine](../../../simulator/v6/phase19/engine.py) uses the inherited loss curve. Raising an early slot's planned yield to 0.9995 costs log(old loss / 0.0005) / β in prevention effort. Pay for that increase, plus the optional local monitoring, by taking equal effort from each scheduled G6 slot. The original yield multiplier, inspection errors, outages, inherited defects and realized build draws still apply. Protection is allocated before outcomes are observed. No effort from a failed build can be reassigned. The first two founder slots have identical thresholds for both continuations.

| Schedule with local start | Effort taken from G6 | G6 nominal yield before | G6 nominal yield after |
|---|---:|---:|---:|
| Binary | 59.7595 | 99.4430% | 98.5830% |
| Three-child fallback | 66.6672 | 99.4430% | 98.3385% |

Both designs still debit 183.88343 total effort units. The new local control costs 0.2 units per path using the existing monitoring price. It reserves a one-hour arming check at 0.5 kW per module immediately before the G6 boundary, from the module's existing isolated supply. Peak module energy including startup and 16 clearances is 260.5 kWh. The two checks require 1 kW total and end before station startup. Neither uses the 40 Wh founder balance remaining after commissioning and restart. The model assumes separate emergency supplies as before. It does not establish site-wide concurrent power sufficiency.

## Local start when the common command fails

The proposal arms a scheduled local start on both existing isolated paths before the normal G6 command. A valid common start takes priority. If it is absent, the local controls can initiate the same startup at the scheduled boundary. There is no retry of a failed path. Neither the startup window nor clearance capacity changes.

For each original eight-state vertex, the conditional common loss probability is D = (1 − λ)d + λh, where h is the shared shutdown indicator. Let c be the fraction of common losses in that state where the fallback succeeds in issuing the start command. The effective residual is D(1 − c). This retains the original state weights, regular outages, dependence and individual path success t = 0.98 − q. The model credits both commands together, then applies the original two path draws. In a double regular outage the probability of usable service conditional on that state is [1 − D(1 − c)]t². A single emergency path cannot produce 50 terminals.

We tested zero, half and full coverage. Coverage describes only loss of command that can be bypassed in time. Shared power, destructive faults, missed local timing and failed arming remain unrescued. The half-coverage case is a sensitivity assumption. The zero-coverage case pays all arming costs. A harmful false activation or a new shared fault introduced by the control is outside this model.

## Held-out comparison

The [pilot](pilot.json) used seed 61901, 50,000 matched missions per scenario and local arming in all four candidates. Rows compare unchanged prevention and protection through G2, G3 and G4 in that order. Columns are two regular stations, one regular, mixed and two emergency. We ranked by the smallest two-regular-station success count without workshop shocks. Through G4 led through G3 by only four missions in 50,000. This screen does not establish optimality.

The [held-out plan](plan.json) uses seed 61902 and 2,000,000 matched potential missions per scenario in blocks of 2,500. The three simulated policies are the unchanged control, G1–G4 protection alone and that protection with the local control charge. All use the original [Phase 18 seven workshop and six clearance settings](../phase18/plan.json). Changing fallback coverage reweights the same local-control counts. The design is exploratory.

For each policy and scenario we evaluate no shock across all draws, plus one-hour and 20-hour restart outcomes at a preassigned boundary. Each of the ten single-shock cells uses 400,000 draws. The count matrices record successes, wins and losses against control in four clearance modes. Binary timing slack absorbs either restart. A second workshop shock or failed restart ends production. Mixtures account for the full shock law before minimizing over clearance states. Potential draws are shared. Do not pool comparisons as independent trials.

One-sided Clopper–Pearson tails of 0.05/1,320 cover two endpoints × three policies × five scenarios × eleven timing strata × four clearance modes. Nonnegative mixtures and minimization preserve simultaneous coverage across the grid. A pass requires the lower bound to reach 95%. Below means the upper bound is under 95%. All other cases are inconclusive. The independent audit uses beta quantiles, closed-form shock weights and an eight-state LP. The sampler hashes ordered successes in control, production, local order, then no shock, one hour, 20 hours, then the four modes, packed least significant bit first per mission.
