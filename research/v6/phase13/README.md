# Phase 13 · How many reserve workshops should start before G2?

**The price of commissioning changes the answer.** In the combined stress model, activating both reserve lines after G1 gave a worst-case estimate of 93.5482% at 2.0 kWh per ordinary attempt. At 2.3 kWh, activating one gave 76.5277% and activating both gave 65.5608%. The second reserve consumes energy that could fund two later attempts. No tested policy established 95% reliability across all five scenarios.

[Study plan](plan.json) · [Learned decisions and held-out counts](results.json) · [Paired comparisons](paired.json) · [Simulator](../../../simulator/v6/phase13) · [Tests](../../../tests/v6/test_phase13.py)

## Held-out results

Each percentage is the minimum across five stress scenarios. The fixed policies commission every affordable ordinary pair immediately. The two G1 policies also activate reserves after the founder builds, in time for G2. The last two columns apply to the adaptive policy.

| Workshop model | Ordinary price | No reserves | One at G1 | Both at G1 | Adaptive | Minimum lower bound | Passes |
|---|---:|---:|---:|---:|---:|---:|---:|
| Independent | 2.0 kWh | 91.4062% | 94.9745% | 95.0184% | 95.0184% | 94.4700% | 2/5 |
| Combined | 2.0 kWh | 51.3424% | 88.2257% | 93.5482% | 93.5482% | 92.9306% | 0/5 |
| Independent | 2.3 kWh | 91.4182% | 94.8986% | 93.7320% | 94.8986% | 94.3441% | 2/5 |
| Combined | 2.3 kWh | 50.1119% | 76.5277% | 65.5608% | 76.5277% | 75.4772% | 0/5 |

The adaptive policy beat the one-line, no-reserve baseline in all 20 paired comparisons. The smallest simultaneous lower bound on that gain was 2.684 percentage points. **That comparison includes access to reserve lines.** Against the best fixed policy by observed rate, the adaptive estimate tied in 17 cells and trailed by at most 0.024 percentage points in three. This second comparison is descriptive. The pilot provides no evidence that fine-grained adaptation is needed once the price is known.

The learned tables never selected half or hold. Only the independent 2.0 kWh degraded case learned a later change after G1. The two additional controls, activating one or both reserves before launch, matched their G1 counterparts with perfect retention and had lower observed rates under combined stress.

## Follow-up · Where does the reserve choice change?

[Fixed-policy sweep](crossover.py) · [Paired counts and bounds](crossover.json)

We reused the combined-stress holdout after seeing the pilot. For the two fixed G1 rules, only the integer number of cost units matters. With ordinary price c in Wh, the budget buys floor(66,540 / c) units. One reserve consumes two units. We tested every attainable unit count between the original prices and recovered the original counts at both endpoints.

| Cost units | One reserve, minimum estimate | Two reserves, minimum estimate |
|---:|---:|---:|
| 28 | 76.5277% | 65.5608% |
| 29 | 84.1505% | 80.8743% |
| 30 | 87.1549% | 88.8338% |
| 31 | 88.0379% | 92.2218% |
| 32 | 88.2097% | 93.2326% |
| 33 | 88.2257% | 93.5482% |

**At 2,218 Wh per ordinary attempt the budget buys 30 units. At 2,219 Wh it buys 29.** Two reserves led in all five scenarios with 30–33 units. One led in all five with 28–29 units. Across scenarios the smallest paired lower bound on the preferred rule's advantage was 0.7682 percentage points at 30 units and 2.1775 points at 29. These are within-scenario comparisons, not differences between table minima.

The follow-up uses the paired method below with 0.05/480 per tail for six budgets, five scenarios, four clearance modes and four win/loss endpoints. The saved lower and upper bounds refer to two reserves minus one. This post-hoc sensitivity analysis is exploratory. The cutoff depends on fixed prices, the two-to-one charge ratio and immediate, reliable reserve activation conditional on shared survival. It needs fresh validation under measured costs and startup risks.

## What the allowance buys

The [isolation ledger](../phase10/isolation/check.py) leaves 66,540 Wh from the founder's 20,000 kWh allowance. The two emergency clearance modules keep their power allocation. Assigning the last 50 g to isolation exhausts 100 kg. **Production lines are assumed to exist at the site.** The prices cover activation only. Manufacture, delivery, power scheduling and independence of the infrastructure still need evidence.

- Start with one funded production line and two dormant reserves. Spend from one balance for the entire mission. An ordinary attempt uses two release credits and one price unit. A reserve needs two price units and no credits. At 2.0 and 2.3 kWh the allowance buys 33 and 28 units respectively. Peak observed expenditure was 66.0 and 64.4 kWh.
- Each released child contributes once. Late credits enter one transition later. Unused credits carry forward through the last decision at G5. Charges precede all outcomes, including failure. In the saved totals, attempts includes ordinary work interrupted by a fatal outage. The interrupted field counts that subset.
- A reserve starts by the next generation unless shared loss intervenes. It then faces normal retention risk. Prepaid reserves face that risk from the first transition. This optimistic startup model favors reserves.
- Independent lines persist and ordinary attempts succeed independently with probability 0.99. Combined stress adds 0.99 retention per line, a 10% chance of one extra generation of delay on successful attempts, and a 0.001 probability per transition of permanent shared loss.
- G6 has at most two terminal builds per productive line. Even without losses, reaching 50 needs at least 24 additions to the founder. At a uniform ordinary price above 66.54 / 24 = 2.7725 kWh, this is impossible under the assumed charges.

## Decision and uncertainty

Success means at least 50 conforming terminals by hour 14,400 with no defective release in any generation. We keep the [Phase 11 mission model](../phase11/README.md), including the three-child fallback when either of the first two founder releases is missing. We train separately by scenario, profile and price, so deployment assumes that regime is known.

At each G1–G5 boundary the controller observes the topology, generation, timely releases, available credits, active and pending lines, reserves and balance. It cannot observe hidden defects or future shocks. It tests all affordable pairs, half rounded up, holding all pairs, and requesting one or both reserves before attempting the remaining affordable pairs. Orders are capped by stock and funds.

For each boundary we simulate 5,000 training missions with a fresh seed from 61301–61305. Earlier decisions follow the tables already learned. We vary the current action on matched missions and continue with immediate ordinary attempts. For each observed state we maximize the worst conditional joint success estimate over the [Phase 10 outage distributions](../phase10/audit/polytope.py) with d = 0.01, λ = 0.01 and q = 0.003. Ties follow menu order. States with fewer than 30 examples default to immediate ordinary attempts. Only deviations are saved. This forward search tests a limited menu and continuation policy. It gives no global optimality guarantee.

Holdout seed 61306 supplies 25,000 missions per scenario in blocks of 2,500. Rules share draws. We minimize the four conditional clearance rates and their respective endpoints over the same outage set. Each Clopper–Pearson tail uses 0.05/960 across two endpoints, six policies, five scenarios, four clearance modes, two prices and two profiles. A lower bound of at least 95% passes. An upper bound below 95% falls short. Other cases are inconclusive.

The [paired analysis](paired.py) separately budgets 0.05/320 per tail for wins and losses against the no-reserve control. It bounds the difference of worst-case rates from below by minimizing lower wins minus upper losses and from above by maximizing upper wins minus lower losses. Neither simultaneous procedure requires independent policies. The intervals condition on the fitted tables and assumed model. This exploratory study leaves the frozen Phase 10 confirmation unchanged.

## Reproduce

Use Python 3.12 with the [pinned dependencies](../requirements.txt) from the repository root.

```sh
python3 -B -m unittest tests.v6.test_phase13
OPENBLAS_NUM_THREADS=1 python3 -B -m simulator.v6.phase13 check --workers 6
python3 -B -m research.v6.phase13.paired
OPENBLAS_NUM_THREADS=1 python3 -B -m research.v6.phase13.crossover check --workers 6
```

The check rebuilds the tables and held-out summaries. The tests independently verify the endpoints with beta quantiles and linear programming and compare the paired report to the saved file. The next useful experiment is to vary reserve activation delays, failure rates and prices independently.
