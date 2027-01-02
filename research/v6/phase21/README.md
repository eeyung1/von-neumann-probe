# Phase 21 · Which generation needs the protection?

**G2 was the weak point.** With 75% of the planned early improvement delivered uniformly, all 210 stress cases passed at each of two G6 penalties. The same average across generations gave a different answer when G2 received no improvement. Under combined stress in degraded conditions, even the upper confidence bound fell below 95% for both penalties.

[Frozen protocol](https://github.com/eeyung1/von-neumann-probe/tree/34db0f8ba0a0923923504f967fb695bd9f44aac1/research/v6/phase21) · [Plan](plan.json) · [Input hashes](lock.json) · [Simulation](../../../simulator/v6/phase21/response.py) · [Counts and digests](counts.json) · [Full grid](grid.csv) · [Audit](audit.py)

## What changed

A mission must deliver 50 conforming G6 probes by hour 14,400 with zero defective releases. We kept the [Phase 20 allocation](../phase20/README.md), including the full G6 debit, no local command bypass, 100 kg founder and 66.54 kWh commissioning and restart allowance.

The four individual misses turn off the **added** protection in one generation and keep full protection in the other three. A build in that generation still has its original chance to succeed. Each of these profiles and the uniform 75% profile average 75% of the added log loss reduction across G1–G4. This simple average gives each generation equal weight. Slot counts and effort differ by generation.

At G6 the steeper case increases the planned log loss penalty by 15% at the same spend. Binary nominal yield falls from 98.5918% to 98.3817%. Under three-child continuation it falls from 98.3494% to 98.0573%. Both remain above the unprotected 98% yield. These are assumed response curves.

## Results

Each row covers five operating scenarios, seven workshop laws and six clearance models. The last column allows slow and failed resets to concentrate on otherwise successful missions as in [Phase 20](../phase20/recovery.py). The pass counts use the standard simultaneous intervals. The additional check gave the same number of cases with lower bounds at or above 95% in every row.

| Early response | G6 penalty | Pass | Inconclusive | Below | Lowest lower bound | Adverse reset lower |
|---|---|---:|---:|---:|---:|---:|
| Full | Planned | 210 | 0 | 0 | 95.2152% | 95.1970% |
| Uniform 75% | Planned | 210 | 0 | 0 | 95.1298% | 95.1112% |
| G1 miss | Planned | 210 | 0 | 0 | 95.2086% | 95.1902% |
| G2 miss | Planned | 200 | 9 | 1 | 94.8191% | 94.7993% |
| G3 miss | Planned | 209 | 1 | 0 | 94.9812% | 94.9621% |
| G4 miss | Planned | 210 | 0 | 0 | 95.1379% | 95.1193% |
| Full | Steeper | 210 | 0 | 0 | 95.2021% | 95.1837% |
| Uniform 75% | Steeper | 210 | 0 | 0 | 95.1150% | 95.0963% |
| G1 miss | Steeper | 210 | 0 | 0 | 95.1951% | 95.1767% |
| G2 miss | Steeper | 199 | 10 | 1 | 94.8059% | 94.7861% |
| G3 miss | Steeper | 208 | 2 | 0 | 94.9588% | 94.9396% |
| G4 miss | Steeper | 210 | 0 | 0 | 95.1190% | 95.1003% |

Every row was weakest in degraded conditions with combined workshop and clearance stresses. With a G2 miss, the joint estimate was **94.9073%** with simultaneous interval **94.8191%–94.9943%** at planned cost and **94.8942%** with interval **94.8059%–94.9814%** at the steeper penalty. Across all 420 matched cases the uniform lower endpoint exceeded the G2-miss upper endpoint by at least 0.124 percentage points.

The difference has a structural explanation. In a binary continuation, one missing G2 child leaves at most 3 × 16 = 48 G6 terminals. The selective third child responds to a founder failure. It cannot reopen that choice after G2. G3 losses remove fewer descendants but can still leave too little slack. The G3-miss intervals straddled 95% in one planned and two steeper cases. No G3 case was conclusively below target.

## How often could the whole G2 improvement be absent?

As a **post hoc sensitivity**, suppose an independently selected fraction p of missions loses the whole G2 gain. All other gains are fully delivered. Within each stress case a sufficient lower bound is (1 − p) × full lower + p × G2-miss lower. Taking the tightest constraint across both penalties and all stress cases gives p ≤ 51.00% with standard recovery or p ≤ 46.20% with adverse reset assignment, rounded down. At 45% the latter bound is only 95.0048%.

This calculation concerns a mixture of two types of mission. It does not estimate the observed frequency of G2 misses, establish a sharp failure threshold, or apply to individual slot failures or misses concentrated in troubled workshops. The [audit](audit.py) reports the unrounded limits.

## Reproduce

The frozen study used seed 62101, one million potential missions per scenario and the same draws for every profile. The five million scenario evaluations share draws. They cannot be pooled as independent observations. Each arm has 11 timing strata and four service modes. Exact binomial tails of 0.05/5280 give simultaneous coverage across all profiles and scenarios by the union bound. The independent calculation used beta quantiles, closed-form workshop weights and 11,520 eight-state linear programs for the primary and adverse bounds. A clean checkout reproduced all counts and ordered outcome digests.

From the repository root use Python 3.12 and [pinned dependencies](../requirements.txt).

```sh
python3 -B -m unittest tests.v6.test_phase21 tests.v6.test_phase21_evidence
python3 -B -m research.v6.phase21.audit
OPENBLAS_NUM_THREADS=1 python3 -B -m research.v6.phase21.study check --workers 8
```

## Physical review

Measure G2 first and G3 next. Record slot-level opportunities, planned and actual prevention effort, build outcome before inspection, rejection cause, recovery and final disposition. Separate the binary and three-child schedules. Keep batch, site, power and shock identifiers so a whole-generation loss of benefit can be distinguished from independent slot failures. Pair those records with the corresponding G6 yields and hold out entire batches for validation.

These simulations identify which production assumptions matter. They supply no measured yield response or evidence that workshops and power systems reproduce themselves. The [independent physical review](../phase18/PHYSICAL-REVIEW.md) remains open.
