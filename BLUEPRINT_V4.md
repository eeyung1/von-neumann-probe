# Von Neumann Probe V4
## Replication fidelity, fault-tolerant manufacturing and mission reliability

**Decision under study.** Can one founder yield at least 50 generation-six probes with no defective release anywhere, with probability at least 95%? These targets define a design exercise. A scientific mission would need to justify them.

V4 retains the V3 six-generation model and adds an explicit hybrid schedule, outage sensitivity, a two-set voting experiment, resource accounting and a reproducibility test. Architecture C is the working simulation reference. Physical qualification remains open.

![Six-generation tree with one missing branch, the fault experiment and recovery budget](ARCHITECTURE.svg)

## 1. Count descendants before counting successes

Each conforming parent through G5 has two preassigned lifetime slots. A failed slot loses its entire subtree. Siblings cannot inherit a slot. Repairs share its original deadline and budget. Each parent can build sequentially, with different parents working in parallel. The upper bound is 126 scheduled slots and 64 terminal positions. At 50 days per slot, the longest fully scheduled path through six pairs of builds spans 600 local days, excluding transport.

**Yield** is the probability that an available slot releases a child before its deadline. **Fidelity** concerns conformance given release. We track these separately because refusing a release prevents its descendants, while admitting a defective child can invalidate the entire mission.

Let Fᵥ(z) give the distribution of terminal count under a live node v. At a leaf Fᵥ(z) = z. For each child u with yield yᵤ the branch contributes a zero count on failure. Assuming independent slot outcomes in the nominal tree,

```text
Fᵥ(z) = ∏ over children u of [(1 − yᵤ) + yᵤ Fᵤ(z)]
P(K ≥ 50) = sum of coefficients 50 through 64 in F₁(z)
P(K = 64) = product of all 126 yields
```

[The solver](simulator/tree.py) multiplies the probability polynomials directly using floating-point coefficients. The founder has index 1, with children 2v and 2v+1. Yields attach to fixed positions in breadth-first order. A missing position never transfers its enhanced yield to a later build.

| Profile | Slots | P(K ≥ 50) | P(K = 64) |
|---|---|---:|---:|
| V3 uniform | All at 0.98 | 85.9969% | 7.8431% |
| V3 early | First six at 0.999, remaining 120 at 0.98 | 96.4982% | 8.8008% |
| V4 hybrid | First four at 0.9995, remaining 122 at 0.995 | 98.7190% | 54.1436% |

The first four hybrid slots are both G1 children and the first G1 parent's two G2 children. Losing **any** G1 or G2 child precludes 50. The independent Monte Carlo check samples the first four successes jointly, then two additional G2 slots. Each remaining generation samples Binomial(2 × living parents, 0.995). On seed 29 it reaches 50 in 987,399 of 1,000,000 trials. This count check excludes shared outages and defects.

The hybrid increases total planned yield increments above 0.98 from 0.114 to 1.908. The comparison illustrates sensitivity to assumed yields. No equal-cost hardware advantage follows.

## 2. Put the 95% decision under stress

Let A mean reaching 50 in the nominal count model, B a defective release at any depth, and S survival of all generation-wide outages. Suppose each generation suffers an independent outage with probability c. Each outage removes the remaining tree. The nominal tree describes outcomes conditional on S. With c = 0.005,

```text
s = P(S) = (1 − c)⁶ = 0.9703725094
a = P(A | S) = 0.9871901487
P(A) = s a = 0.9579421818
```

### Reconstruct the V3 defect budget

For this sensitivity calculation only, carry forward five independent banks with residual decoded block fault probability p = 0.0001, D = 2,000,000 source and child decisions per attempt, and 44 additional parts per million of hazard allocations. Those allocations cover shared environment and repairs (15), controls and manifests (5), physical defects (20), random-error margin exhaustion (2) and common codecs (2).

```text
M₅(p) = 10p³(1−p)² + 5p⁴(1−p) + p⁵
h = D M₅(p) + 0.000044 = 0.00006399700012
R = min(1, Σ h / yᵢ) = 0.0081029844 for the hybrid
```

The division requires positive release floors yᵢ after every relevant conforming history. The union bound charges every potential slot for a first defective release. The nominal reference count process must agree with the real one until that first defect. The additional ten-copy experiment in §3 uses a different fault unit. Carrying over R would require a fresh hazard analysis of any changed decision paths, including recovery and shared controllers.

| Evidence assumed | Lower bound on P(A and no B) | Result |
|---|---|---:|
| R bounds P(B given S) | s × max(0, a − R) | 95.007927% |
| R bounds only P(B) | max(0, s × a − R) | 94.983920% |

The first calculation requires the bound to remain valid among runs surviving every outage. Neither calculation assumes that reaching 50 and avoiding defects are independent. When a lower bound falls below target, the evidence is inconclusive. For the first case the maximum c certified by this inequality is 1 − (0.95 / (a − R))^(1/6), about **0.50138% per generation**. The margin is about 0.00793 percentage points at the chosen c.

## 3. Test how both voters can be wrong

In this separate binary experiment a 1 means a faulty copy. Let X be five independent Bernoulli(p) indicators, now with **p = 0.03 per component**. With probability ρ set Y = X, otherwise draw Y independently from the same law. Each bank set has five distinct members. Copying the vector represents shared failures. For this specific model ρ is also the correlation between the majority-failure indicators. Other dependence mechanisms need their own joint distributions.

```text
q = M₅(0.03) = 0.0002579958
b = P(both majorities fail) = q² + ρq(1−q)
d = P(exactly one fails) = 2(q − b)
```

For independent sets b is about 0.06656 ppm. At ρ = 0.001 it reaches 0.32449 ppm while d moves only from 515.8585 to 515.3426 ppm. At ρ = 1 the sets always agree and b = q. Split-only testing misses that outcome. A double failure describes two wrong votes. Whether an invalid design passes a separate verifier is a further question.

If both correct votes count as success and neither double failure nor unresolved split counts, the fraction r of splits that must be successfully repaired satisfies

```text
1 − b − d + r d ≥ 0.9995
r ≥ (0.9995 − (1 − b − d)) / d    when d > 0
```

At independence this is 3.0870944%. The formula assumes no loss elsewhere. At d = 0 there is no split population. Values above one indicate an unreachable target through split repair alone. The study does not derive manufacturing yield from this voter calculation.

## 4. Estimate rare events and check against enumeration

The event is easy to enumerate here. Enumeration remains the reference, and importance sampling is a candidate for models that outgrow enumeration. Let fₚ(x) = p^k (1−p)^(5−k) for a specific vector containing k faults. For each pair x,y the model and proposal are

```text
Pρ(x,y) = fₚ(x) [(1−ρ) fₚ(y) + ρ I(x=y)]
Q(x,y)  = 0.8 / 1024 + (0.2 / 32) I(x=y)
Z       = I(both wrong) Pρ(x,y) / Q(x,y)
estimate = sum(Z) / n
```

Q draws a uniform five-bit vector and copies it 20% of the time. Otherwise it draws the second uniformly. Q is positive on every pair, so summing QZ over all pairs gives b. Zero contributions stay in the denominator. The standard error is the sample standard deviation of Z divided by √n. The intervals use estimate ± 1.96 SE. This approximation can perform poorly with very small samples or unstable weights.

The calibration run samples counts of equivalent vector pairs rather than generating a billion Python objects. Event pairs with the same total fault count and equality indicator share a weight. Conditional binomial draws generate their multinomial counts. All other draws form the zero-weight remainder. See [methods and measured results](benchmarks/README.md).

Under independent sets, the number of ordinary independent trials needed for a 95% chance of seeing **at least one** double failure is ceil(log(0.05)/log(1−b)) = 45,006,757. This is a detection threshold. One observation alone cannot give a precise rate.

## 5. Budget a repair before treating it as a possibility

The V3 mass estimate is 93 kg of other material, 4 kg of fixed protection and 2.10 kg for five compressed masters. Five 153 MB banks total 765 MB. V4 explores two sets totaling 1.53 GB under the same storage sizing. Hypothesized mass is 0.18 kg media, 0.04 kg packaging and error correction, and 0.06 kg interfaces and thermal hardware. No hardware measurements support that reduction yet.

```text
A = 99.10 − 2.10 + 0.28 + 1.70 + 1.00 = 99.98 kg
```

The last two additions represent early redundancy and structural overhead. This counts the subsystem replacement once. The 126 external 10 g kits add 1.26 kg to a shared depot, before spares. Access, delivery, power, continued supply and depot failures are unresolved dependencies. The proposal cannot establish self-sufficient manufacturing.

Every slot reserves 100 kg, 20,000 kWh and 50 days. V3 allows 45 nominal build days and 18,052.22 kWh under elevated load. Add 320 kWh for early redundancy, conservatively charging that increment to each design compared here. For a mass m no greater than 99.98 kg, use this **illustrative** energy sensitivity in kWh:

```text
available = 20,000 − 18,052.22 − 320 − 188 × (99.98 − m)
```

| Design | Mass | Margin to 100 kg | Available energy | Cycles | Remaining energy | Remaining time |
|---|---:|---:|---:|---:|---:|---:|
| A | 99.98 kg | 0.02 kg | 1,627.78 kWh | 7 | 122.78 kWh | 5.2 h |
| B | 95.00 kg | 5.00 kg | 691.54 kWh | 3 | 46.54 kWh | 70.8 h |
| C | 97.50 kg | 2.50 kg | 1,161.54 kWh | 5 | 86.54 kWh | 38 h |

C gives five modeled cycles with 2.5 kg of headroom. A tolerates little mass variation. For illustration, a normal finished-mass distribution with mean 99.98 kg would need standard deviation at most 20 g / 3.29053 ≈ 6.08 g to keep 99.95% at or below 100 kg. This calculation does not establish a process distribution.

| Sequential stage | Energy | Time at proposed 25 kW limit |
|---|---:|---:|
| Identify and vote | 2 kWh | 1 h |
| Retrieve and stage | 8 kWh | 2 h |
| Critical-path probe | 15 kWh | 4 h |
| Physical rebuild | 160 kWh | 6.4 h |
| Complete independent verification | 30 kWh | 3 h |
| **Total** | **215 kWh** | **16.4 h** |

V3's 25 kW was an average workshop requirement. V4 tests it as a cap by stretching each stage to at least energy / power. This assumes unchanged energy, constant achievable power and no simultaneous loads. The 120-hour remainder and available energy jointly limit complete cycles. Waiting for the depot, peak loads, spare exhaustion and transport could reduce that count. Physical tests would need to establish that a slower rebuild and three-hour requalification preserve performance.

## 6. Keep recovery separate from authorization

A correct reference must identify the approved revision independently of the damaged banks. A vote can nominate a candidate. Missing evidence, conflicting unresolved images, incomplete verification, exhausted resources or expiry must prevent acceptance. A repaired child still needs a complete independent check. No simulator output grants replication authority.

The fixture harness checks a binary candidate against a trusted reference, a supplied verification result and the remaining resource limits. A missing reference causes an immediate hold. Subsequent tests with restored evidence are separate counterfactual checks. They do not reopen a retired slot. Quorum protocols, physical interlocks and authentication remain outside this implementation.

**Decision for V4.** Retain C for simulation. Measure fabrication yield, independent verification, correlated failures, supply reachability and real repair effectiveness before revisiting the mission decision. See [assumptions and proposed experiments](ASSUMPTIONS.md).
