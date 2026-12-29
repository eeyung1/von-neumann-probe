# Reproduce the V4 study

Run from the repository root with CPython 3.14.4 and the standard library. The commands work offline. Python 3.12 introduced the grouped sampler's binomial draw. Other versions may vary in random streams.

```bash
python3 -m unittest discover -v
python3 -m simulator
python3 -m benchmarks
python3 -m simulator --json > my-run.json
```

The checker loads [the inputs](../configs/reference.json), recomputes all fields and compares them with [the reference](reference.json). Counts, names and data types must match. Floating-point comparison permits relative tolerance 1e-10 or absolute tolerance 1e-16. A failed check exits nonzero and identifies the differing field. An independent run can compare the JSON without modifying the reference. The quick option reduces sample counts and has no frozen acceptance criterion.

## 1 · Finite tree

The tree calculator uses polynomial products. An independent count process samples 1,000,000 hybrid trees with an early exit on a first-four loss. The count event is at least 50 terminals before shared outages. Exact probability is 0.9871901487364353 and the simulation gave 987,399 hits, about 1.86 standard errors above expectation. The full-tree probability is 0.5414358955566513. These events differ whenever a branch is lost but at least 50 terminals survive.

## 2 · Rare-event sampler

Every pair of five-bit vectors has a proposal probability of 4/5120, plus 32/5120 when identical. Of 1,024 pairs, 256 have two wrong majorities. Together those pairs carry 30% of proposal mass. We use the same 100,000 draws for each ρ. The table gives probabilities per pair, with absolute probability units throughout.

| ρ | Enumerated | Weighted | Approximate 95% interval |
|---:|---:|---:|---:|
| 0 | 6.656183e-8 | 6.556335e-8 | [6.426992e-8, 6.685679e-8] |
| 0.001 | 3.244911e-7 | 3.209537e-7 | [3.150724e-7, 3.268351e-7] |
| 0.01 | 2.645854e-6 | 2.619467e-6 | [2.562460e-6, 2.676474e-6] |

The denominator includes all 100,000 draws. The confidence interval describes the Monte Carlo error for the specified model. It says nothing about whether 3% is the correct input for a device.

## 3 · Repeated coverage

The grouped run simulates 10,000 experiments of 100,000 draws each. For each event class it samples a count conditional on remaining draws and remaining proposal mass. This preserves the joint multinomial law. We compute the first and second sample moments from the counts. The implementation avoids allocating or iterating over a billion vector pairs.

| ρ | Observed relative bias | Relative standard deviation | Interval coverage |
|---:|---:|---:|---:|
| 0 | −0.00613% | 1.00331% | 94.86% |
| 0.001 | −0.01339% | 0.93176% | 94.91% |
| 0.01 | −0.01504% | 1.10710% | 94.74% |

Relative bias here is the difference between the run mean and truth, divided by truth. Relative standard deviation uses the sample standard deviation across runs divided by truth. A few tenths of a percentage point of coverage variation are plausible over 10,000 runs. Exact unbiasedness in this toy model follows from the likelihood ratio, independent of empirical bias.

Each experiment family starts its own Random instance with seed 29. The three correlation settings within a family reuse draws. The direct and grouped runs are reproducibility checks and should not be combined as independent evidence. The grouped sample order follows the first appearance of event classes in lexicographic vector order.

## 4 · Decision controls and the split-only test

The stress fixtures generate **deliberately forced splits**. The first and third rows condition the independent fault law on disagreement. The other rows inject two shared faults with an additional third fault on a random side.

| Fixture | Injections | Positive checks | Hold checks |
|---|---:|---:|---:|
| Independent split | 500 | 500 | 500 |
| Shared burst split | 250 | 250 | 250 |
| Independent split with depot offline | 150 | 150 | 300 |
| Burst split with depot offline | 100 | 100 | 200 |

Each case tests both an affirmative and a failed verification signal. Outages add a missing-reference hold and a simulated delay of one to six hours before evaluating restored-reference scenarios. Thus 1,000 injections produce 2,250 decisions. Counting positive checks as successful repairs would artificially guarantee success. These weights define stress coverage only.

Separately, consider 1,000 representative, independent trials drawn from real split cases, each with a single observed outcome. With a rounded null recovery rate of 3.09%, the probability of at least 40 rescues is 0.06232. At least 41 gives 0.04424, crossing a one-sided 5% threshold. This is a **prospective experiment**. The fixture policy checks do not supply these observations.

## 5 · Regression boundaries

Tests enforce probability mass, ancestry, V3 anchors, ρ extremes, proposal support, exact likelihood weighting, outage bounds, resource arithmetic, configuration rejection and quarantine controls. Recheck all assumptions before drawing conclusions from a modified configuration. The study does not measure wall-clock hardware repair time, field fault frequencies or autonomous behavior.
