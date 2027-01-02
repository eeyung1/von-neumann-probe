# Can a growing workshop population miss the deadline?

**Yes.** Permanent workshops cannot become extinct in the model below. Yet with one starting line, a 99% independent chance of commissioning each addition on time gives only **73.2303%** probability of filling every binary parent position through G6. Two initial lines raise that probability to **96.1610%**.

[Calculation](stochastic.py) · [Numerical results](stochastic.json) · [Independent tests](../../../../tests/v6/test_phase10_stochastic.py) · [Prior deterministic model](GROWTH.md)

All probabilities here are illustrative inputs or calculations. No hardware rates were measured. The finite model assumes every scheduled child contributes if enough lines are available. Meeting every capacity deadline is a stronger requirement than having enough positions for 50 terminals and does not ensure successful builds. Keep these results separate from the frozen Phase 10 mission bounds.

## 1. Survival and commissioning are different events

For an unrestricted binary process, each active line serves two children over one period. The existing line remains operational with probability r. Its children jointly commission one new line with probability s. Both events are independent, as are distinct lineages and periods. Each surviving line can try again. Without delay the count of operational successors is the sum of two Bernoulli variables.

- Generating function F(z) = (1 − r + rz)(1 − s + sz).
- Mean successor count m = r + s. The expression 2s applies when both opportunities have the same success probability.
- For one initial line, the eventual extinction probability q is the smallest solution of F(q) = q in [0, 1]. For n independent initial lines it is qⁿ.

Factoring the quadratic gives q = (1 − r)(1 − s)/(rs) when m > 1. When m ≤ 1, extinction is certain except for exactly one guaranteed successor per line. In that deterministic case F(z) = z and q = 0. For background see [Roch, Notes 15, Theorem 15.5](https://people.math.wisc.edu/~roch/grad-prob/gradprob-notes15.pdf).

At r = 1 and s = 0.99, m = 1.99 and q = 0. At r = s = 0.99, m = 1.98 and q ≈ 0.00010203. The calculation does not cover shared catastrophes. For example, if a permanent fleet-wide loss occurs independently each period with fixed probability b > 0, survival through n periods is at most (1 − b)ⁿ. Eventual extinction is certain in that model even when the mean in a normal period exceeds one.

## 2. Delay changes the clock

If every generation takes exactly T(1 + δ) and produces m successors on average, the equivalent growth factor per original time interval T is m^(1/(1 + δ)). This follows by equating compounded growth over the longer interval. Dividing m by 1 + δ gives a different quantity. A mean duration alone does not determine growth for random delays.

Alternatively let parents keep working while each successful addition independently takes one extra interval with probability ℓ. Pending additions cannot fail in transit. In the unrestricted process the expected active count satisfies

```text
A(g+1) = [r + s(1 − ℓ)] A(g) + sℓ A(g−1).
```

Substituting A(g) proportional to x^g yields the positive growth root reported by the code. At r = s = ℓ = 1 the root is (1 + √5)/2 ≈ 1.618. Waiting changes activation times but preserves the eventual family tree under these assumptions. A period with zero active lines and a pending addition is not extinction.

## 3. Exact event enumeration for the six-generation schedules

Use the [original parent sequences](README.md) and five transitions, G1→G2 through G5→G6. Start with n lines and none pending. Pool one contribution per scheduled child and make one attempt per pair, carrying an odd contribution forward. This yields 1, 2, 4, 8, 16 attempts for binary and 1, 3, 4, 8, 16 for flexible. Extra lines cannot produce unscheduled children.

The dynamic program keeps the probability of each (active, pending) state. At each boundary it draws surviving active lines, successful new commissions and the delayed subset by summing binomial probabilities. Previously pending lines enter service. A failed commission consumes its pair. If next-generation capacity is insufficient, discard that probability permanently. A fatal shared event removes the entire path. We enumerate counts numerically without Monte Carlo.

For binary with one seed, missing any opportunity breaks the full schedule. Under independence the probability is [rs(1 − ℓ)]³¹ × (1 − b)⁵. With permanent lines, no late arrivals or shared loss, reaching 95% requires s ≥ **99.834675%**. With two seeds exactly one missed commission is tolerable, yielding s³¹ + 31(1 − s)s³⁰.

### Equal initial capacity

All cases use two starting lines for each topology. Unless overridden, s = 99%, r = 100%, ℓ = 0 and b = 0. Each row uses the same full-participation criterion. The last columns show the minimum initial line count reaching 95% under that row's assumptions.

| Case | Binary | Flexible | Initial lines, binary | Initial lines, flexible |
|---|---:|---:|---:|---:|
| Independent commissions | 96.1610% | 95.7986% | 2 | 2 |
| One shared commission result per generation | 96.0596% | 95.0990% | 1 | 2 |
| Retention r = 99% | 85.8376% | 89.2357% | 3 | 3 |
| Late probability ℓ = 10% | 31.3779% | 42.7958% | 5 | 4 |
| r = 99%, ℓ = 10%, fatal b = 0.1% per transition | 23.7673% | 34.7121% | 6 | 5 |

Shared commissioning means all proposals in one generation succeed together or fail together, with independent results across generations. With one binary seed this increases the chance of no misses from 0.99³¹ to 0.99⁵ = 95.0990%. With two seeds the shared result lowers the probability slightly because a failed batch can consume more than the one-line reserve. Correlation has no universal direction for this deadline event. A fatal shared outage has a separate effect. The illustrative b is per transition and must not be substituted for a measured mission probability.

## 4. Limits and verification

Commissioning time, survival and outages still need calibrated data. The model assumes funding for all attempts. The [1.905 GWh lower bound](README.md) covers the minimum successful ancestry's build energy alone. Extraction, workshop construction, maintenance and power delivery need separate budgets. A joint replay would require defining how a shortfall changes routing, child production and verification. Multiplying this table by mission probabilities would assume an unsupported relationship.

Run from the repository root with the [V6 dependencies](../../requirements.txt).

```sh
python3 -B -m research.v6.phase10.workshops.stochastic --check
python3 -B -m unittest tests.v6.test_phase10_stochastic
```

Checks include the binary closed form, direct enumeration of individual histories with delayed arrivals, the zero-loss limit of the prior model and a search for the first initial count reaching 95%. No frozen mission draws are repeated.
