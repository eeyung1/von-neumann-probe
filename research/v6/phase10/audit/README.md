# Phase 10 mathematical review

[Confirmation](../README.md) · [Frozen evidence](../evidence) · [Eight-state enumeration](polytope.py) · [Paired pilot](pilot-histogram.json) · [Resampling results](paired-results.json)

**The five-scenario pass survives independent minimization.** The minimum simultaneous mission lower bound is **95.090444%**. Coverage follows from a finite-sample bound under the binomial sampling assumptions. Power depends on the assumed population. The calculations below use only the archived Phase 10 counts and an earlier Phase 9 pilot replay. No new Phase 10 missions were drawn.

## 1. Derive the outage model from event probabilities

Let A, B and H indicate primary outage, backup outage and common emergency shutdown. There are eight possible triples. Let π(a,b,h) be their nonnegative probabilities in the dependent component, summing to one. Define r = P(A), p = P(B), d = P(H), z = P(A and B).

- Fix p by scenario at 0, 0.15 or 0.40, and fix d = 0.01.
- Require r ≤ 0.02. The regular outage model mixes independent outages with maximally overlapping ones, so pr ≤ z ≤ min(p,r). The upper limit follows from nonnegative probabilities. The lower limit is linear because p is fixed. In expectation form it is E[A(p−B)] ≤ 0. Negative regular dependence is outside the model.
- Within the dependent component, allow any overlap of H with the regular states. In the independent component retain the same regular joint law and draw H independently with probability d. Weight the dependent component by λ = 0.01. Thus the shutdown probability used to price cell (a,b,h) is (1−λ)d + λh. The parameter λ is a mixture weight.

Let x₂, x₁, xₘ, xᵢ be conditional success probabilities for two regular stations, one regular station, mixed service and two emergency stations respectively. Conditional on avoiding shutdown, assume independent emergency starts with probability t = 0.98 − 0.003 = 0.977 per path. The model assumes the conditional mission draws are independent of the external outage mixture.

| Regular stations left | No common shutdown | Common shutdown |
|---|---|---|
| 2 | x₂ | x₂ |
| 1 | (1−t)² x₁ + [1−(1−t)²] xₘ | x₁ |
| 0 | t² xᵢ | 0 |

The last row follows because a lone module can clear at most 16 workshops and produce at most 32 probes. Let U and D denote the two table columns indexed by 2−a−b. Write w = (1−λ)d + λh. The objective is the minimum over π of the sum of π(a,b,h) times [(1−w)U + wD] across the eight triples. This is linear in π. The eight-state formulation allows arbitrary dependence of shutdown on the two regular outages inside its dependent component. It does not allow arbitrary dependence on build quality or module-specific failures.

### Independent solution

The feasible region is closed, bounded and nonempty, so a linear minimum occurs at a vertex. At a vertex, the three independent equalities (normalization and two fixed marginals) can be extended to a full-rank system by binding inequalities. If j of the two regular-outage inequalities are used, 5−j nonnegativity constraints must be fixed to zero. This leaves 3+j potentially nonzero coordinates. Degenerate vertices can have additional zero coordinates.

[The enumerator](polytope.py) solves every such system using rational arithmetic and rejects singular systems and infeasible solutions. It examines 56 + 140 + 56 = 252 bases per distinct p. It deduplicates the resulting distributions, then enumerates the four pairs of module-start outcomes for each cell. Neither a simplex solver nor a shutdown-priority assumption is required. Only the final product with measured conditional rates or bounds uses floating point.

| p | Distinct vertices | Scenarios |
|---:|---:|---|
| 0 | 4 | Nominal |
| 0.15 | 16 | Degraded |
| 0.40 | 16 | Severe, common failures, expensive transfers |

[Regression tests](../../../../tests/v6/test_phase10_math.py) compare all 15 archived mission estimates and endpoints against enumeration, the [original LP](../screen.py) and the [geometric calculation](../verify_evidence.py) to absolute tolerance 10⁻¹². They also test boundaries and a reversed service ordering where the greedy shortcut cannot be assumed.

## 2. Simultaneous coverage with paired draws

For each mission index i let Yᵢ be the vector of 20 success indicators, one for each scenario and service state. Allow arbitrary dependence among the coordinates of Yᵢ. Assume independent, identically distributed mission rows under the simulator's sampling model. This suffices for each column total Kⱼ to have marginal distribution Binomial(n, θⱼ). Correlation across generations within one mission is allowed. Dependence between successive mission rows would require another analysis.

For each column invert the two exact binomial tails at δ = 0.05/40. At any fixed θⱼ each one-sided error has probability at most δ, including the boundary cases. Therefore

```text
P(any of 20 lower or 20 upper endpoints misses)
    ≤ sum of the 40 one-sided error probabilities
    ≤ 40δ = 0.05.
```

On the complementary event, every lower endpoint is at most its true probability and every upper endpoint is at least its true probability. Each feasible service mixture uses nonnegative weights, including a possible residual weight on zero success. The inequalities hold simultaneously for every mixture. Taking the minimum separately on each surface preserves order, even if different minimizers attain the three answers. Hence all five worst-case mission probabilities are simultaneously covered with probability **at least 95%**. No multiplication of scenario pass probabilities, pooling of samples or independence between columns is needed. This result does not bound errors in the physical assumptions.

## 3. Joint power under the paired pilot distribution

Power here means the chance that all five lower bounds clear 95% in a repeat study at specified population probabilities. This retrospective calculation treats Phase 9's paired empirical distribution as the population. It cannot establish the actual population probabilities.

[The pilot extractor](pilot.py) replayed seed 60901 in 400 blocks of 2,500 rows. It recorded one 20-bit mask per row, with bit 4i+j indexing scenario i and service state j in the orders in the [histogram](pilot-histogram.json). There were 54 distinct masks in 1,000,000 rows. Every one of the 20 marginal sums matched the archived [Phase 9 counts](../../phase9/results.json). This reconstruction recovers the simulator's pilot pairing. Equal marginal counts alone do not establish a pairing.

[The resampling calculation](paired.py) used PCG64 seed 61004 to draw 100,000 multinomial count vectors of size 2,000,000 from those 54 frequencies. Each replicate preserves the joint outcome law across all five scenarios and four service states. It recomputes all 20 exact lower endpoints and minimizes the five weighted surfaces over the enumerated vertices.

| Event under the empirical pilot | Hits out of 100,000 | Estimate | 95% Monte Carlo interval |
|---|---:|---:|---:|
| All five lower bounds pass | 99,984 | 99.984% | 99.9740%–99.9909% |
| All 20 conditional intervals cover their pilot probabilities | 99,162 | 99.162% | 99.1036%–99.2176% |

The two intervals describe resampling error separately. They exclude uncertainty about the pilot distribution. The second row is a diagnostic for this population. The coverage guarantee comes from the proof above.

### Cross-check without resampling

For the [original conservative bound](../INDEPENDENT-POWER.md), take the 0.005 binomial quantile kⱼ of each pilot marginal at n = 2,000,000. Even at those counts the minimum mission lower bound is 95.014894%. By monotonicity, passing is guaranteed whenever every count reaches its threshold. Subtracting the sum of all 20 probabilities P(Kⱼ < kⱼ) from one gives a joint power floor of 90.065736% under those marginal assumptions, regardless of pairing.

The paired histogram gives a tighter check. In every pilot row the four expensive-transfer bits agree. Under this empirical distribution alone, the expensive-transfer pass event is therefore a single count crossing with probability parameter 0.952134. Its worst service factor is 0.998806130358. The smallest count whose exact lower endpoint times that factor reaches 0.95 is 1,903,193. The binomial survival probability at that count is an upper bound on joint power.

For the other 16 coordinates, take the 10⁻⁸ binomial quantile in each. At these counts the smallest of the other four lower bounds is 95.057780%. By another union bound their combined shortfall probability is at most 1.590 × 10⁻⁷. Subtracting that bound from the expensive-transfer pass probability brackets joint power at approximately **99.98119% to 99.98121%** under the empirical model. This agrees with the resampling interval. The reduction uses the observed pilot masks only. No such identity is assumed for the original confirmation draws.

## 4. What the archive can verify

The [manifest](../evidence/confirmation-lock.json) fixes the source and parameters, and the [results](../evidence/confirmation-results.json) preserve the sufficient counts for the reported marginal bounds and mission calculations. The confirmation used 800 blocks per scenario, with shared draw addresses across scenarios. The original run recorded neither row-level histories nor block fingerprints. Counts cannot identify row order. Even a full deterministic replay matching the counts would establish reproducibility of the totals without proving the original sequence was identical.

For future runs, record the code revision, package versions, seed and block index together with an ordered digest of the inputs and paired outcome masks for each block. Retain these at execution time. No retrospective digest can supply that historical evidence. Hardware calibration and review remain open.

## Reproduce from the repository root

Use Python 3.12 and the [pinned dependencies](../../requirements.txt). The following commands do not execute the frozen Phase 10 simulation.

```sh
python3 -B -m research.v6.phase10.audit.polytope
python3 -B -m unittest tests.v6.test_phase10_math
python3 -B -m research.v6.phase10.audit.paired > /tmp/paired-review.json
diff research/v6/phase10/audit/paired-results.json /tmp/paired-review.json
```

To reconstruct the histogram from the earlier **Phase 9 pilot only**, run

```sh
python3 -B research/v6/phase10/audit/pilot.py --workers 4 > /tmp/pilot-review.json
diff research/v6/phase10/audit/pilot-histogram.json /tmp/pilot-review.json
```
