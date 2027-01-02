# When does a spare branch improve fleet reliability?

**Adaptive verification and clearance capacity in a six-generation probe simulation**

Von Neumann Probe · V6 research paper · Working draft for independent review

[Study protocol](PHASE5_PROTOCOL.md) · [Parameters and seeds](phase5-plan.json) · [Paired results](phase5.json) · [Simulator](../../simulator/v6) · [Tests](../../tests/v6)

**Follow-up.** [Phase 6](PHASE6.md) tests the capacity forecast proposed below. The frozen selection missed the required lower bound in two scenarios. The original Phase 5 results and assumptions are preserved here.

[Phase 7](phase7/README.md) independently checked the one-backup forecast candidate on new synthetic draws. It cleared all five original scenarios but failed the wider robustness requirement.

[Phase 8](phase8/README.md) added two independently powered clearance modules. Four of five scenarios cleared the stress criterion. Expensive transfers remained inconclusive, and the selected forecast triggered for every history.

[Phase 9](phase9/README.md) tested dependence between regular outages and emergency shutdowns at unchanged marginal rates. Four scenarios passed under independence, and only the nominal scenario passed under worst-case overlap.

## Abstract

A binary fleet loses its ability to reach 50 terminal probes if one of four second-generation builds fails and no recovery is available. A third founding branch can absorb that loss, but it shortens each build window and increases sensitivity to shared infrastructure. We compared seven policies across 36 synthetic conditions. In the primary one-million-mission comparison, two clearance stations, conditional use of a third verifier and late reassignment produced **97.6627% joint success**, versus **94.4383%** for the earlier adaptive policy. The gain was 3.2244 percentage points with a simultaneous 95% interval of 3.1508 to 3.2979 points. The new policy lost under degraded and severe conditions. A separate analysis varying only station availability placed the crossover at an estimated **5.27% outage probability** per generation. The earlier policy had the lowest worst-case loss on the finite screen. These results identify clearance availability as a priority for measurement. No physical reliability claim follows from the simulation.

## 1. Research question

Under what conditions can a fleet improve mission success by adding an early branch, redirecting work after failures and changing which inspections it trusts?

The [V5 study](../v5/DEVELOPMENT.md) examined bounded repairs under a binary tree. Six binary generations yield 64 terminal slots. Losing a G2 subtree removes 16, leaving 48. The [V6 pilot](README.md) compared 56 policies using a finite sample-average optimization, following the general approach of Kleywegt and colleagues [1]. [Phase 2](PHASE2.md) exposed the cost of reassignment. [Phase 3](PHASE3.md) tracked inherited defects, a shared carrier and downstream delays. [Phase 4](PHASE4.md) showed that a single clearance station can impose a different ceiling of 49 terminals under three-bank inspection.

Verification raises a related problem. Knight and Leveson [2] found correlated failures among separately developed programs. Their experiment motivates testing shared causes here. It supplies no fault probabilities for probe hardware. We ask whether a noisy indication of common reference use is sufficient to improve inspection choices and whether distributed clearance can support those choices on time.

## 2. Model and methods

### 2.1 Mission and observables

The founder has 14,400 hours to complete six generations. Each design reserves 126 builds, each capped at 100 kg, 20,000 kWh and 25 kW. The binary schedule reserves 2, 4, 8, 16, 32 and 64 positions. The alternative reserves 3, 6, 8, 16, 32 and 61. A parent has two sequential shifts after G1. Parent workshops run in parallel. The extra founding build divides the deadline into 13 shifts instead of 12.

Let K be the conforming G6 count and D the number of generations with at least one defective release. Under the modeled admission constraints, the two mission indicators and screening loss are

$$
J = \mathbf{1}\{K \ge 50,\ D=0\}, \qquad
R = \mathbf{1}\{D \ge 2\}, \qquad
L = 1-J+10R.
$$

An intermediate defective release already fails the mission. The additional penalty reflects a deliberate preference against continued propagation. We report the two outcomes separately. A policy can improve J while worsening R.

A stationary Gaussian process drives generation-wide power, depot, manufacturing and A/B reference states. Conditional build and vote draws are separate. Each completed candidate has a 0.003 intrinsic defect probability. A released defective parent independently transmits its defect to each actual child with probability 0.5. All enabled inspection banks must accept. A permissive reference accepts any candidate. Otherwise each bank uses a five-voter majority with independent 0.04 error probability per vote. No physical repairs are attempted in this comparison.

### 2.2 Choosing verifier banks

Banks A and B use different references with latent correlation 0.6. At the start of a mission, C copies one of those reference trajectories with probability q, otherwise it uses an independent trajectory. The controller observes neither the hidden choice nor true candidate quality.

A diagnostic reports independent or shared before each generation. Let Z equal +1 for an independent indication and −1 otherwise. Starting at equal prior odds, the controller assumes diagnostic accuracy 0.8. Its log odds for independence at generation g are

$$
\ell_g = \log(4)\sum_{i=1}^{g} Z_i.
$$

The controller enables C when the log odds are nonnegative. Ties enable C. The device remains installed when bypassed, so hardware and prevention costs remain. Skipping its inspection saves 3.5 hours. The G3 dispatcher retains the conservative full-inspection timing allowance. Lower actual diagnostic accuracies deliberately test miscalibration. Conditional independence of diagnostic errors is an assumption.

### 2.3 Capacity and multistage decisions

- **G1.** The first two builds receive identical prevention funding under both continuations. If both pass and the quoted transfer is infeasible or installed clearance capacity is insufficient for the planned second jobs, continue with binary branching. Otherwise attempt the third founding build. Neither future station outages nor future failures are visible.
- **G3.** Offer orphaned jobs to available second shifts in surviving workshops. One carrier handles outbound delivery and the return journey. At the reference price, outbound travel needs 300 kWh at 20 kW plus a handoff of 0–12 hours. The return takes 15 hours at 10 kW. Scale multiplies these costs and the 0.65 kg transfer charge.
- **G4–G6.** One or two stations clear workshops in arrival order, breaking ties by workshop index. A backup outage removes the second station for that generation. Power failure still disables the entire generation. With two identical servers, sorted arrival i waits for completion i−2 if both servers are busy.
- **G6.** The three-child schedule omits three second jobs to maintain 126 reservations. At hour 500 of G6, all parent readiness states must be available. Reassign second jobs with missing or late parents to spare workshops when a round trip fits before the next shift. Keep the original slot draw and inherit from the new parent. A future inspection result cannot influence assignment.

The model debits 0.6 prevention effort units for the extra station, 0.2 for monitoring and 0.25 for late routing. These charges reduce protection of the first nine slots. They are sensitivity assumptions. Capital mass and construction of distributed infrastructure remain unspecified.

### 2.4 Capacity bound

In an otherwise perfect three-child fleet with ABC inspection, one shift lasts 14,400/13 hours and a build requires 1,085.5 hours. With clearance time h and m available stations, at most

$$
\min\left(61,\ 32 + m\left\lfloor\frac{2(14400/13-1085.5)}{h}\right\rfloor\right)
$$

terminals can finish for h greater than zero. This grants every workshop its first child and counts how many can clear early enough for two builds. At 2.5 hours, one station gives an upper bound of 49. The actual fixed order produces 47 because two early workshops lack second reservations. With two stations, the last workshop clears in 40 hours, inside the 44.38-hour allowance for two builds. All 61 then fit in a perfect mission. The bound assumes ABC remains enabled and cannot be applied unchanged to generations that bypass C.

### 2.5 Experimental design

The screen crossed q in {0, 0.5, 1}, transfer scale in {1.5, 2.7}, clearance duration in {0, 2.5} hours and three regimes. The backup outage probability applies independently at G4, G5 and G6.

| Regime | Latent persistence | Diagnostic accuracy | Backup outage probability |
|---|---:|---:|---:|
| Nominal | 0.9 | 80% | 0% |
| Degraded | 0.9 | 60% | 15% |
| Severe | 1 | 50% | 40% |

Each policy faced the same 15,000 draws per screen condition. We retained each policy's largest total loss and the prespecified comparison cells. The fresh check included eight distinct cells. The primary cell used one million missions with nominal operation, half sharing, 1.5× transfers and 2.5-hour clearance. Each other cell used 100,000. Cells reuse underlying potential draws, so their counts must not be pooled as independent observations.

For each paired difference, count wins and losses and divide their difference by the mission count. Bound each discordant probability with exact binomial tails, then subtract opposite endpoints. Bonferroni allocation across four tails for each of 80 contrasts gives at least 95% simultaneous coverage conditional on the simulator. The station sensitivity analysis has a separate family. The reported intervals quantify sampling uncertainty only.

## 3. Results

### 3.1 Primary comparison

All counts below are missions per million. Every row uses the same potential draws. AB and ABC denote permanently enabled banks. The dynamic rule can bypass C.

| Schedule and inspection | Joint successes | Repeats | Joint success |
|---|---:|---:|---:|
| Three-child, one station, ABC | 0 | 502 | 0% |
| Three-child, two stations, ABC | 967,450 | 550 | 96.7450% |
| Phase 4 switch, one station, ABC | 944,383 | 526 | 94.4383% |
| Switch, two stations, AB | 967,243 | 1,088 | 96.7243% |
| Switch, two stations, ABC | 967,450 | 550 | 96.7450% |
| Switch, two stations, dynamic | 968,271 | 571 | 96.8271% |
| Full policy including G6 reassignment | 976,627 | 572 | 97.6627% |

The Phase 4 policy chose binary 984,191 times. The two-station policies retained the third founding slot throughout this cell. This explains why the two three-bank rows with two stations agree. The full policy recorded 673,487 late transfers. Each transfer is a reassigned job, not a mission rescued.

| Paired contrast | Joint success gain, percentage points | Simultaneous 95% interval |
|---|---:|---:|
| Two stations versus one, fixed three-child ABC | +96.7450 | [96.6803, 96.8086] |
| Dynamic versus AB | +0.1028 | [0.0735, 0.1321] |
| Dynamic versus ABC | +0.0821 | [0.0674, 0.0968] |
| Adding G6 reassignment to dynamic | +0.8356 | [0.8009, 0.8702] |
| Full policy versus Phase 4 switch | +3.2244 | [3.1508, 3.2979] |

Dynamic inspection reduced repeats by 517 per million compared with AB. Compared with ABC, it added 21 observed repeats, with a simultaneous interval from approximately −0.5 to +43.0 per million. The full policy won 32,887 discordant pairs against Phase 4 and lost 643. It also recorded 46 more repeats, with an interval spanning zero. The primary gain therefore does not establish a reduction in repeated defective releases.

### 3.2 Stress results

Holding half sharing, transfer cost and clearance time fixed, the policy ranking reversed as conditions deteriorated.

| Regime | Phase 4 switch | Full policy | Difference in percentage points |
|---|---:|---:|---:|
| Nominal | 94.4383% | 97.6627% | +3.2244 |
| Degraded | 94.520% | 87.311% | −7.209 |
| Severe | 95.514% | 69.975% | −25.539 |

Late reassignment still improved on dynamic inspection alone by 3.135 points under degraded conditions and 6.525 under severe conditions. It could not replace missing clearance capacity. At 2.7×, fully shared references and severe congestion, late reassignment cost 0.025 points compared with dynamic alone. The transfer budget prevented its use while setup effort was still spent.

The Phase 4 switch had the smallest worst screen loss, 1,088 per 15,000 missions. The full policy's worst was 4,730. These maxima occur in different cells. The adverse rechecks do not prove an optimum over untested conditions. The original 95% research target was exceeded in the primary simulation but was not sustained across the screen.

### 3.3 Exploratory analysis of station availability

After observing the reversal, we held the other primary inputs fixed. On a new seed we forced every combination of G4, G5 and G6 backup availability using 100,000 identical mission draws per history. The Phase 4 control had 94,458 successes. The full policy had 97,661 whenever the backup worked in G6 and 36,874 whenever it failed in G6. In this sample the earlier outage history did not change the success counts.

For an independent outage probability p in each generation, each history with k outages has weight p to the power k times (1−p) to the power 3−k. Summing the eight weighted differences simplifies in this sample to

$$
\widehat{J}_{\mathrm{full}}-\widehat{J}_{\mathrm{Phase\ 4}} = 0.03203-0.60787p.
$$

The estimated advantage changes sign at **5.27%**. Weighting the eight simultaneous paired bounds gives crossings at **4.93% and 5.62%**. The full policy leads below the lower crossing and trails above the upper crossing within this model. This threshold is specific to the synthetic primary conditions. It is neither a measured outage rate nor a hardware specification.

## 4. Interpretation and limitations

The extra station changes which tree is feasible. A policy that commits to three initial children because two stations are installed becomes sensitive to the second station at the terminal deadline. Under one station, adding verifier checks can consume the slack needed for the fiftieth terminal. The earlier binary switch sacrifices some nominal output but offers substantially more slack in this experiment.

The next decision should depend on evidence about terminal-stage availability. A useful follow-up would compare a controller that prices a forecast of G6 capacity before G1 with the installed-capacity rule tested here. Diagnostic errors may share causes with the verifier faults they aim to detect. The model also omits the extra station's construction, common dispatcher failures, positioning delays and recovery from an interrupted return flight. The finite screen cannot establish physical feasibility or external validity.

## 5. Reproducibility and provenance

The study extends [Phase 4 at commit 0f363d1](https://github.com/eeyung1/von-neumann-probe/tree/0f363d10a958a8e01fd1199201961c48ad237135). Use CPython 3.12.16 with the pinned packages. The [plan](phase5-plan.json) records seeds 60501, 60502 and 60503. The [reference](phase5.json) includes the full grid, selected cells, pair counts, conditional outage histories and fitted coefficients. The commands compare without overwriting the references.

```sh
python3 -m pip install -r research/v6/requirements.txt
python3 -B -m unittest discover
python3 -B -m benchmarks
python3 -B -m simulator.v5.replay --workers 4
python3 -B -m simulator.v6 --check
python3 -B -m simulator.v6.phase2 --check
python3 -B -m simulator.v6.phase3 --check
python3 -B -m simulator.v6.phase4 --check
python3 -B -m simulator.v6.phase5 --check --workers 4
```

An initial implementation selected minimum-loss cells for rechecking. The corrected analysis selects maximum loss and verifies each selection against all 36 cells. The primary case was specified separately. The final replay includes the correction. Internal checks include a heap-based clearance oracle, common G1 thresholds, deterministic deadline cases, paired count reconciliation and serial versus parallel replay. External replication remains open.

## References

1. A. J. Kleywegt, A. Shapiro and T. Homem-de-Mello (2002). [The Sample Average Approximation Method for Stochastic Discrete Optimization](https://doi.org/10.1137/S1052623499363220). SIAM Journal on Optimization.
2. J. C. Knight and N. G. Leveson (1986). [An Experimental Evaluation of the Assumption of Independence in Multiversion Programming](https://doi.org/10.1109/TSE.1986.6312924). IEEE Transactions on Software Engineering.
