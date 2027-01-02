# Von Neumann Probe

Can a self-replicating fleet deliver **50 conforming probes in six generations** without releasing a defective probe? In a binary tree, losing one of four second-generation builds caps output at 48. This project tests which changes to repair, branching and inspection can close that gap within fixed mass, energy and time limits.

[V5](research/v5/DEVELOPMENT.md) studies when to spend scarce resources on prevention or repair. [V6](research/v6/phase17/README.md) adds shared faults, production capacity and recovery timing. All reliability figures are simulations under assumed failure rates. Physical validation remains open.

## V6 Phase 22 · One replacement build

[Results and replay](research/v6/phase22/README.md) · [Frozen protocol](research/v6/phase22/PROTOCOL.md) · [All 7,560 cases](research/v6/phase22/grid.csv) · [Draft PR #2](https://github.com/eeyung1/von-neumann-probe/pull/2)

Moving one terminal slot forward after a failed G2 release cleared all 2,520 modeled stress cases with a minimum simultaneous lower bound of **96.8419%**. Allowing G3 to use the slot when G2 succeeded raised the minimum to **96.9987%**. Both designs assume local supplies and a parent workshop capable of a third consecutive build. Physical review remains open.

### Phase 21 · Generation-specific production stress

[Results and replay](research/v6/phase21/README.md) · [Frozen protocol](research/v6/phase21/PROTOCOL.md) · [All 2,520 comparisons](research/v6/phase21/grid.csv) · [Draft PR #2](https://github.com/eeyung1/von-neumann-probe/pull/2)

Uniform delivery of 75% of the planned G1–G4 improvement passed all 210 cases at both tested G6 penalties. With the same average response but no added protection at G2, the worst upper bound fell below 95% at both penalties. Measuring G2 production separately is the first priority for physical review.

### Phase 20 · Production confirmation

[Results and replay](research/v6/phase20/README.md) · [Frozen protocol](research/v6/phase20/PROTOCOL.md) · [All 1,470 comparisons](research/v6/phase20/grid.csv) · [Draft PR #2](https://github.com/eeyung1/von-neumann-probe/pull/2)

Early production protection alone passed all 210 stress cases on fresh draws. The lowest simultaneous lower bound was **95.2296%**. When reset outcomes could concentrate on otherwise successful missions, the lower bound was **95.2115%**. Halving the assumed early improvement left one case unresolved under that additional check. Independent measurements of production yield, recovery and site resources remain open.

### Phase 19 · Early production protection and local clearance

[Study and replay](research/v6/phase19/README.md) · [Budget and assumptions](research/v6/phase19/METHOD.md) · [Full grid](research/v6/phase19/grid.csv) · [PR #2](https://github.com/eeyung1/von-neumann-probe/pull/2)

Redistributing prevention effort toward G1–G4 cleared all 210 wider stress cases in simulation. The smallest simultaneous lower bound was 95.2370% with production changes alone and 95.3680% when local starts bypassed half of shared command failures. The earlier gains cost terminal yield. The production response, fallback coverage and site infrastructure still need physical verification.

### Phase 18 · Wider stress and physical review

[Stress study](research/v6/phase18/README.md) · [Physical review brief](research/v6/phase18/PHYSICAL-REVIEW.md) · [Full results](research/v6/phase18/results.json)

The reference model again passed in all five scenarios. Under the earlier clearance stress with clustered workshop shocks, degraded conditions had an upper bound of **94.9863%**. Even perfect rescue of every shocked mission cannot restore 95% under the wider combined clearance stress with unchanged no-shock performance. External physical review remains open.

### Phase 17 · Confirmation and independent review

[Review and replay guide](research/v6/phase17/README.md) · [Frozen protocol](research/v6/phase17/PROTOCOL.md) · [Results](research/v6/phase17/results.json) · [PR #2](https://github.com/eeyung1/von-neumann-probe/pull/2)

All five scenarios passed the 95% criterion on two million fresh potential missions per scenario. Degraded conditions had the lowest simultaneous lower bound at **95.150386%**. Under stronger clearance faults that bound fell to **95.008355%**. The study assumes one successful restart within an hour with 99% probability and lower-power carrier returns for expensive transfers.

### Phase 16 · Restoring one early line

[Early restoration comparison](research/v6/phase16/README.md) · [Results](research/v6/phase16/results.json)

A 4 kWh restoration after G1 or G2 improved expensive-transfer conditional success by about 0.0036 percentage points. The final study retained the all-generation recovery policy.

### Phase 15 · Recoverable outages and lower-energy returns

[Recovery and transfer study](research/v6/phase15/README.md) · [Matched results](research/v6/phase15/results.json) · [Simulator](simulator/v6/phase15)

All five scenarios cleared 95% in simulation with one paid restart and a lower-power carrier return for expensive transfers. The smallest simultaneous lower bound was 95.0962% under degraded conditions. Changing G3 routing provided most of the transfer benefit. The assumed 99% recovery within one hour and the 5 kW return over 54.675 hours still need physical validation.

### Phase 14 · Can 99.5% activation reliability restore 95% mission success?

[Activation study](research/v6/phase14/README.md) · [Follow-up counts](research/v6/phase14/target-results.json) · [Simulator](simulator/v6/phase14)

Only two of five scenarios passed with 99.5% activation success, zero extra delay and 2 kWh per ordinary attempt. In 500,000 fresh conditional missions per scenario, expensive transfers had the lowest joint estimate at 94.6115% and an upper bound of 94.7018%. Even with permanent workshop loss removed, its lower bound reached only 94.9940%.

### Phase 13 · How many reserve workshops should start before G2?

[Budgeted commissioning study](research/v6/phase13/README.md) · [Held-out counts](research/v6/phase13/results.json) · [Simulator](simulator/v6/phase13)

With 66.54 kWh available once and workshop hardware assumed on site, the best fixed choice under combined stress switched from two reserves at 2.0 kWh per ordinary attempt to one at 2.3 kWh. The adaptive policy matched the best fixed estimate in 17 of 20 comparisons and trailed slightly in three. No policy established 95% reliability in all five scenarios.

### Phase 12 · When should workshops expand?

[Held-out comparison](research/v6/phase12/README.md) · [Paired results](research/v6/phase12/paired.json) · [Simulator](simulator/v6/phase12)

In 25 paired comparisons, attempting all available workshop additions immediately gave higher mission success than waiting for a forecast of at least 50 conforming terminals. Three initial lines with independent commissioning had a worst estimate of 95.1742%. Three of five lower bounds cleared 95%. Costs of supplying and expanding workshops remain uncalibrated.

### Phase 11 · Workshop capacity inside the mission

[Integrated pilot](research/v6/phase11/README.md) · [Results](research/v6/phase11/results.json) · [Simulator](simulator/v6/phase11) · [Tests](tests/v6/test_phase11.py)

The simulator now limits parent builds to available production lines. Released children can jointly commission new lines. With two starting lines and independent 99% commissioning, all five estimates exceeded 95% but only three lower bounds cleared the target. Sharing each generation’s commissioning outcome put all five upper bounds below 95%. These exploratory results use 100,000 missions per scenario. The original confirmation remains conditional on available fabrication capacity.

### Phase 10

[Phase 10 confirmation and verification](research/v6/phase10/README.md) · [Archived counts](research/v6/phase10/evidence/confirmation-results.json) · [Frozen manifest](research/v6/phase10/evidence/confirmation-lock.json) · [Original run](https://github.com/eeyung1/von-neumann-probe/actions/runs/53002530676)

The fixed clearance design passed the 95% lower-bound criterion in all five synthetic scenarios using two million potential missions per scenario. Expensive transfers had the smallest simultaneous lower bound at **95.090444%**. When three failure parameters were increased together in a separate sensitivity check, that bound fell to 94.950937%. The 50 g isolation allowance and failure assumptions still need physical validation.

### Phase 9

[Phase 9 shared power loss](research/v6/phase9/README.md) · [Protocol](research/v6/phase9/PROTOCOL.md) · [Results](research/v6/phase9/results.json) · [Simulation](simulator/v6/phase9) · [Numerical audit](research/v6/phase9/audit.py)

With one million fresh simulated missions per scenario, **four of five scenarios** met the 95% lower bound when emergency shutdowns were independent of regular outages. Only **one of five** passed when those outages overlapped as much as their individual probabilities allowed. In the degraded case, raising the conditional emergency shutdown probability during a double regular outage from 5% to about 8.57% exhausted the margin. The actual degree of overlap remains unknown.

### Phase 8 and earlier work

[Phase 8 report and replay instructions](https://github.com/eeyung1/von-neumann-probe/tree/research/v6.0/research/v6/phase8) · [Simulation code](https://github.com/eeyung1/von-neumann-probe/tree/research/v6.0/simulator/v6/phase8) · [Working paper](https://github.com/eeyung1/von-neumann-probe/blob/research/v6.0/research/v6/PAPER.md)

Earlier experiments found that a spare branch can absorb early losses, but transfer delays can erase the advantage. A third verifier helped most when it used a different reference. In Phase 7, the one-backup design met the 95% reliability criterion in five original scenarios and only one under wider stress.

Phase 8 added two independently powered clearance stations and tested 27 combinations of hardware and forecast settings. The selected design met the 95% lower confidence bound in **five of five original scenarios and four of five under stress**. With expensive transfers, the worst-case estimate was 95.1214% and the lower bound was **94.9819%**. The full reliability requirement remains open.

All nine forecast settings for the two-station design tied on the worst-case score. The selected rule always triggered, so this experiment leaves the value of using forecast history unresolved.

[Phase 8 protocol](research/v6/phase8/PROTOCOL.md) · [Selection record](research/v6/phase8/lock.json) · [Confirmation data](research/v6/phase8/results.json) · [Numerical audit](research/v6/phase8/audit.py)

## Earlier V6 experiments

[Phase 7 confirmation](research/v6/phase7/README.md) · [Frozen protocol](research/v6/phase7/PROTOCOL.md) · [Results](research/v6/phase7/results.json)

The one-backup, 5% forecast policy cleared the 95% lower bound in all five original synthetic scenarios. Under wider forecast bias and correlated terminal outages, only one scenario remained above the target throughout the range. The degraded scenario reached a worst-case estimate of 90.6936%.

[Phase 6 validation](research/v6/PHASE6.md) · [Frozen protocol](research/v6/PHASE6_PROTOCOL.md) · [Selection record](research/v6/phase6-lock.json) · [Validation data](research/v6/phase6.json)

The frozen policy cleared the 95% lower bound in three of five synthetic scenarios. It missed in nominal and degraded conditions. A separate one-backup forecast comparison warrants a fresh test. The reliability target remains unresolved across the full set.

[V6 research paper](research/v6/PAPER.md) · [Phase 5 protocol](research/v6/PHASE5_PROTOCOL.md) · [Robustness results](research/v6/phase5.json)

In one million synthetic missions, two clearance stations, dynamic inspection and terminal reassignment achieved 97.6627% joint success against 94.4383% for the Phase 4 switch. The ranking reversed under stress. With other primary inputs held fixed, the estimated advantage disappeared near a 5.27% backup outage probability per generation.

[Phase 4 results](research/v6/PHASE4.md) · [Stress protocol](research/v6/PHASE4_PROTOCOL.md) · [Replay](research/v6/PHASE4.md#replay)

The third verifier's benefit depended on its reference. In 150,000 synthetic missions with full carrier returns, an independent third reference reduced repeat missions from 151 to 5. Always sharing an existing reference left 151. A separate congestion test found a 49-terminal upper bound for the fixed three-child, three-bank design. Adaptive branching avoided that limit.

[Phase 3 results](research/v6/PHASE3.md) · [Inheritance and transport protocol](research/v6/PHASE3_PROTOCOL.md) · [Reproduce Phase 3](research/v6/PHASE3.md#replay)

With one carrier and strict shifts, binary overtook flexible routing near 1.40× reference transfer cost. Allowing later workshops to absorb delays kept routing ahead through the modeled mass limit. In a separate synthetic test under strong persistence, an independent third verifier bank reduced missions with repeated defective releases from 237 to 6 per 200,000.

[Phase 2 results](research/v6/PHASE2.md) · [Persistence and routing protocol](research/v6/PHASE2_PROTOCOL.md)

Under strong fault persistence, flexible three-child routing beat binary by 1.760 percentage points at the reference transfer cost. At 1.5 times that cost it fell behind by 0.314 points. Both designs used different verifier lineages. These synthetic comparisons assume three setup effort units for routing.

[First V6 experiment](research/v6/README.md) · [Protocol](research/v6/PROTOCOL.md) · [Reproduce all 56 policies](research/v6/README.md#replay)

A three-child schedule with two verifier lineages gained 2,848 joint successes per 100,000 synthetic missions against the V6 binary comparator under shared faults. All seven recovery allocations tied for this design in training. Physical performance remains unknown.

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
