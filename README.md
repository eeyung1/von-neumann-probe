# Von Neumann Probe

Can a self-replicating fleet deliver **50 conforming probes in six generations** without releasing a defective probe? In a binary tree, losing one of four second-generation builds caps output at 48. This project tests which changes to repair, branching and inspection can close that gap within fixed mass, energy and time limits.

**V5 is on `main`.** It studies when to spend scarce resources on prevention or repair. **V6 is active research** on [`research/v6.0`](https://github.com/eeyung1/von-neumann-probe/tree/research/v6.0) in [draft PR #2](https://github.com/eeyung1/von-neumann-probe/pull/2). All results are simulations under assumed failure rates. Physical validation remains open.

## V6 progress through Phase 8

[Phase 8 report and replay instructions](https://github.com/eeyung1/von-neumann-probe/tree/research/v6.0/research/v6/phase8) · [Simulation code](https://github.com/eeyung1/von-neumann-probe/tree/research/v6.0/simulator/v6/phase8) · [Working paper](https://github.com/eeyung1/von-neumann-probe/blob/research/v6.0/research/v6/PAPER.md)

Earlier experiments found that a spare branch can absorb early losses, but transfer delays can erase the advantage. A third verifier helped most when it used a different reference. In Phase 7, the one-backup design met the 95% reliability criterion in five original scenarios and only one under wider stress.

Phase 8 added two independently powered clearance stations and tested 27 combinations of hardware and forecast settings. The selected design met the 95% lower confidence bound in **five of five original scenarios and four of five under stress**. With expensive transfers, the worst-case estimate was 95.1214% and the lower bound was **94.9819%**. The full reliability requirement remains open.

All nine forecast settings for the two-station design tied on the worst-case score. The selected rule always triggered, so this experiment leaves the value of using forecast history unresolved.

## V5 research

**Can one bounded repair improve on protecting seven early builds?** In one synthetic development scenario P6 gained 1,688 joint successes per million paired missions over P2. All three hardware designs followed the same recovery paths. The cost of prevention and real defect exposure remain unknown.

**Where the reserve comes from matters.** Charging the same three modeled effort units to first-generation protection lost 1,602 successes per million against P2. Charging them to second-generation protection gained 1,402. The model has no measured conversion from effort to physical resources.

[Reserve cost study](research/v5/RESERVE_COST.md) · [Calibration templates](research/v5/intake/README.md) · [Results and limitations](research/v5/DEVELOPMENT.md) · [21 cells](research/v5/results/paired.json) · [Failure challenges](research/v5/results/challenges.json) · [Example trace](research/v5/results/transfer.json)

Run the checks from the repository root with CPython 3.12 or later. The last command repeats the development study offline, including one million paired missions per design. It leaves the frozen references unchanged.

```sh
python3 -B -m unittest discover
python3 -B -m benchmarks
python3 -B -m simulator.v5.replay --workers 4
```

[Research roadmap](research/README.md) · [Contributing](CONTRIBUTING.md) · [V5 blueprint](BLUEPRINT_V5.md) · [Protocol](research/v5/PROTOCOL.md) · [Study data](research/v5/study.json)

## Blueprint V4

**How much does one failed build cost a self-replicating probe fleet?** Lose one child in generation two and the best possible outcome falls from 64 terminal probes to 48. Our reference mission needs 50. Even perfect later builds cannot make up that loss.

This is a computational reliability study by [eeyung1](https://github.com/eeyung1). It follows six generations of a hypothetical binary fleet, compares independent and correlated errors, and asks how many repairs fit a fixed resource budget.

[Read the blueprint](BLUEPRINT_V4.md) · [Reproduce the benchmarks](benchmarks/README.md) · [Inspect assumptions](ASSUMPTIONS.md) · [Follow the public discussion](DISCUSSION.md)

![Simulation architecture showing a missing branch and three models for population, voting faults and repair](ARCHITECTURE.svg)

## Run it locally

Use CPython 3.12 or later from the repository root. The simulator uses only the standard library and runs offline. The frozen reference was produced with **CPython 3.14.4** on Linux.

```bash
python3 -m simulator --quick
python3 -m unittest discover -v
python3 -m benchmarks
```

The last command reruns the full reference study, checks every result against the committed [JSON](benchmarks/reference.json) and exits nonzero on a mismatch. For exact replay use the reference Python version. Random number implementations can vary between versions.

## What the model says

| Question | Reference result |
|---|---:|
| How often do at least 50 reach G6 under the hybrid yields, before outages? | 98.7190% |
| How often with an additional 0.5% shared outage risk per generation? | 95.7942% |
| Lower bound for reaching 50 with no defective releases, given a conditional defect ceiling | 95.0079% |
| Same lower-bound question with only a marginal defect ceiling | 94.9839% |
| Both five-copy majorities wrong, independent 3% component errors | 6.6562 × 10⁻⁸ |
| Both wrong with set-fault correlation 0.001 | 3.2449 × 10⁻⁷ |

**The mission decision depends on evidence we do not yet have.** The 95% threshold sits between two bounds. The tree assumes manufacturing yields, the voter experiment uses synthetic faults, and the budget model counts affordable repairs. None measures a physical probe's reliability.

## Try a different scenario

Copy [the configuration](configs/reference.json), edit one parameter and keep the baseline intact.

```bash
cp configs/reference.json scenario.json
python3 -m simulator --config scenario.json --json > scenario-results.json
```

Try raising `outage_per_generation` to 0.006 or adding 0.1 to `copy_probabilities`. Compare the mission bounds and the rate of simultaneous errors. These are separate sensitivity experiments. The simulator never converts a voting failure into a defective release without a model for that transition.

## Review the work

- [Tree](simulator/tree.py) computes the exact terminal distribution and independently samples live populations.
- [Voting faults](simulator/faults.py) enumerates all 1,024 pairs and calibrates a weighted estimator.
- [Recovery](simulator/recovery.py) tests decision logic and compares three mass and energy budgets.
- [Tests](tests/) cover limiting cases, probability identities, adverse decisions and reproducibility.

The project has no equipment interface or operational release authority. Contributions that challenge the assumed failure distributions or supply reproducible measurements are especially useful. See the [MIT license](LICENSE).
