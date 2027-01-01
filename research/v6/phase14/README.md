# Phase 14 · Can 99.5% activation reliability restore 95% mission success?

**Only two of five scenarios passed.** The tested proposal gives both reserve and ordinary workshop activations 99.5% success, no extra generation of delay and an ordinary charge of 2 kWh. With 99% line retention and a 0.1% permanent shared loss probability per transition, even the simultaneous upper bounds for nominal, degraded and expensive transfers fall below 95%.

[Follow-up protocol](target.json) · [Counts and bounds](target-results.json) · [Pilot plan](plan.json) · [Pilot results](results.json) · [Engine](../../../simulator/v6/phase14/engine.py) · [Tests](../../../tests/v6/test_phase14.py)

## Fixed-size follow-up

After screening nine alternatives, we tested a single proposal on a fresh stream. We fixed the [protocol](target.json) locally before running it and committed it with the results. Seed 61402 supplies 500,000 conditional missions per scenario in blocks of 2,500. Scenarios share random draws. We keep the four clearance modes paired within each mission. No pilot counts enter this analysis.

| Scenario | Success given no permanent loss | Joint success | Simultaneous lower | Simultaneous upper | Decision |
|---|---:|---:|---:|---:|---|
| Nominal | 95.3430% | 94.8672% | 94.7769% | 94.9564% | Below |
| Degraded | 95.1631% | 94.6883% | 94.5974% | 94.7779% | Below |
| Severe | 96.1729% | 95.6930% | 95.6120% | 95.7729% | Pass |
| Common | 96.0469% | 95.5676% | 95.4853% | 95.6488% | Pass |
| Expensive transfers | 95.0859% | 94.6115% | 94.5199% | 94.7018% | Below |

A pass requires the lower bound to reach 95%. An upper bound below 95% rules out the target at the stated confidence level under the assumed model. Other outcomes are inconclusive. The result tests sufficiency at this specific point. It does not establish necessary reliability, cost or delay thresholds.

## Why shared loss matters

Let C be the probability of at least 50 conforming G6 probes by hour 14,400 with zero defective releases, conditional on avoiding permanent workshop loss. C includes the adverse terminal clearance distribution. A permanent workshop loss at any of the five G1–G5 boundaries eliminates subsequent production. With independent probability f per transition, joint success is

**J = C × (1 − f)⁵.**

The simulator draws the conditional paths and applies the survival factor exactly. At f = 0.001, survival is 99.5010% and C must reach 95.4764%. This calculation assumes the permanent loss events are independent of each other, line quality, demand and clearance faults. A dependent hazard would require a different calculation.

Inverting gives the largest tolerable per-transition f as 1 − (0.95 / C)^(1/5) when C ≥ 0.95. Expensive transfers bind at **0.01808% per transition** using the point estimate. Using the simultaneous upper bound gives 0.03717%. Using the lower bound gives no feasible value, even at zero loss, because C has a lower bound of 94.99397%. The saved null represents that case. Removing permanent loss would leave four passes and one inconclusive result. The point estimate is a sensitivity calculation, not a certified failure budget.

## What changed since Phase 13

[Phase 13](../phase13/README.md) already gave reserves certain startup by G2 conditional on shared survival. Ordinary attempts had 99% success and 10% extra delay risk in combined stress. Phase 14 separates these probabilities. Both reserves are purchased after G1, cost twice the ordinary price each and require no release credits. A successful delayed reserve starts at G3. Failed activations consume energy and cannot retry. Newly active lines first face retention loss at the next transition. The controller continues to commission every affordable ordinary pair and keeps the selective three-child fallback.

The single 66.54 kWh allowance, two isolated emergency clearance modules, 50 g total isolation allowance and assumption of pre-positioned production hardware carry over. No physical calibration, extra power source or change to the frozen Phase 10 evidence is implied.

## Exploratory screen

Seed 61401 supplies 50,000 conditional missions per scenario. Each row reports the smallest joint estimate and lower bound over five scenarios. The baseline uses Phase 13 combined assumptions on fresh draws. The last four variants are relative to the both-instant proposal unless specified.

| Variant | Minimum estimate | Minimum lower | Passes |
|---|---:|---:|---:|
| Phase 13 combined baseline | 93.7383% | 93.3552% | 0/5 |
| Baseline with 99.5% reserves | 93.6766% | 93.2917% | 0/5 |
| Baseline with 99.5% ordinary | 94.0106% | 93.6361% | 0/5 |
| 99.5% ordinary, certain reserves, no delays | 94.7093% | 94.3580% | 2/5 |
| 99.5% for both, no delays | 94.7073% | 94.3559% | 2/5 |
| Reserves delayed to G3 | 93.2901% | 92.8935% | 0/5 |
| Ordinary price reduced to 1.8 kWh | 94.7073% | 94.3559% | 2/5 |
| Both starts certain, no delays, 99% retention | 94.7132% | 94.3621% | 2/5 |
| Perfect retention | 94.7152% | 94.3641% | 2/5 |

The baseline and the first two variants keep the ordinary delay risk. The pilot upper bound of 95.0421% for expensive transfers under the both-instant proposal motivated the larger follow-up. The pilot comparisons are descriptive. Matching estimates at two prices do not establish equivalence at all prices.

## Statistical and replay checks

For each of four clearance modes we use Clopper–Pearson bounds with Bonferroni tails of 0.05/360 for the pilot and 0.05/40 for the separate follow-up. We minimize rates and endpoints over the [Phase 10 outage distributions](../phase10/audit/polytope.py) at d = 0.01, λ = 0.01, q = 0.003, then multiply by the survival factor. There is no independence requirement between arms, modes or scenarios for these bounds. The two studies have separate confidence families.

The tests compare the baseline to Phase 13 mission by mission with explicit permanent loss events, check delayed and failed reserve accounting, and independently recompute bounds using beta quantiles and linear programming.

Run from the repository root with Python 3.12 and the [pinned dependencies](../requirements.txt).

```sh
python3 -B -m unittest tests.v6.test_phase14
OPENBLAS_NUM_THREADS=1 python3 -B -m simulator.v6.phase14 check --workers 6
OPENBLAS_NUM_THREADS=1 python3 -B -m research.v6.phase14.target check --workers 6
```

The next question is whether recoverable outages and better transfer clearance can increase the conditional success margin enough to accommodate a measured shared-loss rate.
