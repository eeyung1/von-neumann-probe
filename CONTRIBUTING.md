# Contributing to Von Neumann Probe

V5 development experiments are available for independent replay. You can still submit a calculation, a counterexample, a test or a proposed change for later review. The project studies computational reliability. Keep examples offline and reproducible.

## Pick a question

Start with the [research roadmap](research/README.md). Choose a single ID, such as V5.0.1-B. Read the [V5 blueprint](BLUEPRINT_V5.md), [protocol](research/v5/PROTOCOL.md) and [study data](research/v5/study.json). If someone has already opened a related pull request, link it and describe what your work adds.

A useful first contribution is a small independent calculation of the restart cutoffs. State how you model consumption, show one failure just inside a cutoff and one just outside it, and explain which limit decides the outcome.

## Work on a branch

Fork [the repository](https://github.com/eeyung1/von-neumann-probe) on GitHub. A fork containing only the default branch is fine. The commands below fetch the research branch directly from the original repository. Replace `YOUR-USERNAME` with your GitHub username and choose a descriptive branch name.

```sh
git clone https://github.com/YOUR-USERNAME/von-neumann-probe.git
cd von-neumann-probe
git remote add upstream https://github.com/eeyung1/von-neumann-probe.git
git fetch upstream refs/heads/research/v5.0-protocol
git switch -c research/restart-cutoffs FETCH_HEAD
git rev-parse HEAD
```

Record that starting revision in your pull request. Put a proposal in a new file such as `research/proposals/restart-cutoffs.md`. Keep V4 reference files and V5.0's frozen definitions intact. If your proposal changes a rule, state the original rule, proposed revision and effect on earlier comparisons.

## Verify the result

Use CPython 3.12 or later. Exact baseline replay uses CPython 3.14.4 on Linux. The current simulator uses only the standard library. From the repository root run

```sh
python3 --version
python3 -B -m unittest discover -v
python3 -B -m benchmarks
git diff --check
```

These commands run the V4 and V5 tests and reproduce the V4 baseline. Run `python3 -B -m simulator.v5.replay --workers 4` for the full V5 development comparison. Include a separate command or a worked derivation for your contribution. Add regression tests for code changes. Investigate mismatches without regenerating the reference to make them pass. Label skipped or unavailable checks.

For experiments, include units, assumptions, inputs, seeds, denominators and uncertainty. Distinguish analytical results, synthetic examples and measurements. Give a source and permission to share any external dataset. Keep personal information, credentials and machine-specific paths out of the diff.

## Submit your work

For the example proposal, after creating the file, run

```sh
git add -- research/proposals/restart-cutoffs.md
git diff --cached --check
git diff --cached
git commit -m "Check V5.0.1-B restart limits under uniform consumption"
git push -u origin research/restart-cutoffs
```

Open a GitHub pull request from your branch. Choose **eeyung1/von-neumann-probe** as the base repository and **research/v5.0-protocol** as the base branch. Check the Files changed tab to make sure it shows only your contribution.

Include these details in the description.

- Roadmap ID, starting revision and question tested
- Method, assumptions, units and any change to the resource budget
- Reproduction steps, observed results and one failure or boundary case
- Remaining uncertainties and the decision your evidence supports

Negative findings and corrections are welcome. Review may wait until the maintainer resumes work. Contributions are made under the repository's [MIT license](LICENSE).
