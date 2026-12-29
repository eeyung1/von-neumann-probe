# V5.0 experiment protocol

**Protocol date** 29 December 2026 · **Stage** design freeze before implementation · **Scope** offline numerical experiments.

[Mathematical specification](../../BLUEPRINT_V5.md) · [Study plan and numerical anchors](study.json) · [V4 controls](../../benchmarks/README.md)

## 1. Decision and scope

Compare the probability of 50 or more conforming terminal probes by day 600 with no defective release and no resource violation. The primary contrast is **P6 minus P2 within each hardware design**. It asks whether adding bounded recovery to seven protected builds helps after paying for the recovery capacity. Secondary contrasts are P1 versus P0, P2 versus P1, P3 versus P0, P4 versus P0, P5 versus P3 and P6 versus P5. Report all outcomes, including infeasible cells.

Keep three evidence sets separate.

1. **Regression controls** reproduce V4 and the already explored nominal calculations. These data are public and cannot count as a holdout.
2. **Synthetic challenges** apply declared stressors to expose failure modes. Report results by stratum. Do not infer population frequencies from injected cases.
3. **Confirmatory trials** require independently justified input distributions, a frozen implementation and an untouched evaluation set. This protocol specifies their analysis. No such observations are currently claimed.

## 2. Policy matrix

Cross every row with hardware A, B and C. The 21 cells are planned comparisons. The frozen V4 count calculation is repeated as a common control, not three separate measurements. In the event study P0 uses the hybrid schedule with the same inspection and resource accounting as the other rows. Report it separately from the original V4 count.

| ID | Starting schedule | Permitted response to one detected G2 failure |
|---|---|---|
| P0 | V4 hybrid | Close the failed branch. |
| P1 | Protect six | Close the failed branch. |
| P2 | Protect seven | Close the failed branch. Primary comparator. |
| P3 | V4 hybrid | One local partial repair, no transfer. |
| P4 | V4 hybrid | One full replacement using previously reserved parent resources. |
| P5 | V4 hybrid | One partial repair with an optional transfer from the other child slot of the same parent. |
| P6 | Protect seven | Local partial repair, then consider a sibling transfer, then a full replacement. Select at most one intervention before acting. |

For P3, P5 and P6, consider the largest supported restricted capacity first, in order 8, 4, 2. In P6 finish testing local options before transfer options. Full replacement restores capacity 16. The analytical benchmark also tests full restoration as its own case. No repeated escalation after a failed attempt. A separate sensitivity experiment may force a single cap. A repair must meet a predeclared restricted specification. If no such specification is justified, mark the action unsupported.

**Decision time.** On the first detected G2 failure, evaluate the allowed options with the information available then. No intervention if a G1 loss is already known. A pair of failures visible at the same time is resolved in ascending slot order. Consume the one global intervention right at that first evaluation, including a decision to decline. Never wait to observe future outcomes or use the analytical eligibility event as an oracle. A plan requiring future donor capacity must be rejected. Only a closed sibling of the failed G2 slot may donate released residual stock. In this sequential schedule, a first-child failure cannot draw stock from a future second child. A second-child failure can draw from the first child only after its obligations are covered. Locally feasible actions must pass all stock, peak-power, reference, verification and remaining-time checks. Unknown mandatory limits block the action. Detectable out-of-budget actions are refused, and a simulator that actually overspends fails validation.

**Action costs.** Inspection, transport, transfer and action overhead must be budgeted before selection. Apply the 25 kW cap per workshop shared by all of its simultaneous loads. Record workshop assignments and any upstream shared supply limit with the scenario. A 45-day restart after hour 120 cannot succeed in the current slot, even with a fresh kit. Log the rejection before spending resources.

**Shared envelope.** Give each policy the same 126 original reservations and 126 assigned external kits. Record any additional depot, verifier, transport or contingency allocation as a debit against a named source before the run. For each action record planned and actual draws, waste, residual stock and any sacrificed donor options. A design that needs extra capacity either reallocates a declared budget, with the resulting loss modelled, or is infeasible in that comparison. Report an expanded envelope only as a separate sensitivity, never as a matched comparison. The equal-effort curve is a mathematical control until its costs are linked to the physical ledger.

## 3. Inputs required before execution

The [study plan](study.json) identifies open inputs. Unknown values must remain explicit. The next phase can implement and test the ledger with synthetic fixtures before measurements exist.

| Input | Evidence and units required |
|---|---|
| First attempt | Eligible starts, refusals, failed inspections, yields, lateness and resource draws by site, generation and process. Identify any previous recovery. |
| Damage and timing | Cause, occurrence, detection delay, condition of residual parts, restart options and deadline. |
| Stock and delivery | Part compatibility, inventory and salvage mass in kg, location, availability, delivery loss, queue and transit hours, energy in kWh. |
| Recovery | Required parts, restricted capacity, stage duration, kWh, concurrent kW, restored function, renewed failure, downstream quality and deadline compliance. |
| Verification | Blinded ground truth, false accept and reject counts, missing references, shared dependencies and independent check cost. |
| Common causes | Which attempts share batch, power, depot, reference or software state, duration, conditional event law and observed exposure. |

Split calibration and evaluation by independent production batch or site before fitting. Hold related attempts together. Log every eligible opportunity, including refusals and failed runs. Establish scenario weights from separate evidence or keep results stratified. Publish the input manifest, data provenance, units, fit, uncertainty set, policy and simulator revisions, seed schedule and sample size before opening evaluation data. Record amendments as a new protocol revision. No retroactive changes to the primary comparison.

## 4. Required checks and stress experiments

Run checks in order. Failures stop downstream claims.

1. **Frozen baseline.** From the repo root on CPython 3.14.4 run `python3 -B -m unittest discover` and `python3 -B -m benchmarks`. Require all 25 V4 tests and all benchmark fields to match. Compare the three frozen file digests with the study plan.
2. **Analytical anchors.** Verify assigned effort, opportunity probabilities, q and η thresholds from the blueprint to absolute tolerance 1e−10 on probabilities. Cross-check using both slot polynomials and a live-count recurrence. Start with three surviving G2 parents and draw the next population from Binomial(2k, p) four times. For cap 2^d, require 4−d consecutive single-slot successes before adding descendants from d binary levels. Convolve both count laws. Also check η = 0, 0.95 and 1. Numerical anchors exclude shared causes, donor penalties and defects.
3. **Accounting fixtures.** Test zero available material, donor stock below cap, full cap, zero transfer loss, total transfer loss, incompatible parts, repeated transfer IDs, future donor availability and an occupied power supply. Reconcile each material and energy ledger after every event. A transfer cannot increase system stock. Baseline C supports five nominal cycles in isolation. Verify refusal of a sixth and of a cycle started after hour 1,183.6. A 215 kWh allowance alone cannot authorize a release.
4. **Time and topology.** Inject one forced failure in every G1–G6 position at 10%, 50%, 90% and 99% of its 1,200-hour slot window, with other initial attempts successful. Use immediate detection in the base fixture. Repeat G2 with 6 and 24 hours of detection delay. Test each failure separately, a simultaneous pair of G2 failures under two distinct G1 parents, and a known G1 loss. Preserve fixed positions. Report the number of reachable G6 slots and actual on-time releases.
5. **Common causes.** At per-generation outage probabilities 0, 0.005 and 0.006 compare independent draws with one mission-wide Bernoulli draw repeated in all six generations, preserving the marginal per-generation probability. In this catastrophic model analytic survival is respectively (1−c)^6 and 1−c. Dependence need not reduce survival. Separately force depot loss, shared bad batch, unavailable reference, common verifier error and independent verifier errors, then a joint depot and power outage. Track missed opportunities as well as wrong releases.
6. **Recovery challenges.** With P0 yields and mandatory sibling funding, verify that no more than half the analytical eligibility probability has a timely donor. Test both five-member checks against a shared bad reference and record the cost of each. For each cap force η values in the study plan in the isolated analytical experiment. In event trials derive η from the whole eligible cohort and report each stage's attrition. Never multiply an imposed η by a second copy of the same loss. Test no available kits against the explicit hypothesis that an additional 1.30 kg store is accessible. The latter requires a compatible parts list and a funding source. If the donor loses a future opportunity, include that loss. Report reserve cost even on runs with no failure.

## 5. Estimation and decision rules

**Pairing.** Use the same initial conditions and scenario draws within each policy comparison. Pair on the whole mission, including missions where no intervention is needed. Key primitive draws by study version, phase, scenario, replicate, generation, slot, action, attempt and cause. Use one shared key for each shared cause. Branching must not shift unrelated draws. Record the generator version and deterministic key encoding. Reserve seed 29 for V4 replay. Use distinct development and evaluation namespaces. Keep evaluation draws unopened until freeze.

**Sample size.** For the primary synthetic population comparison use 1,000,000 paired missions per hardware design per declared population scenario. Share the same missions across policies. No stopping on a favorable result. Exhaustive and deterministic fixtures run once per specified case. If compute limits interrupt a run, label it incomplete and resume the same indexed replicates. For physical evidence, preregister sample size from the observed calibration variance, minimum relevant effect and number of independent batches. Increased simulated sample size cannot reduce uncertainty in unmeasured inputs.

**Estimates.** Report joint successes, total trials, conditional and marginal results, and each component failure count including overlaps. Compute paired differences from per-mission indicators. For independent mission draws use one-sided exact binomial limits on J and on the paired win and loss probabilities. A conservative lower limit for improvement is the lower win limit minus the upper loss limit. For M frozen population scenarios use tail probability 0.05/(9M) for each of three limits per hardware design across all three designs. This controls the primary family by a union bound. Treat the remaining comparisons as exploratory. If missions share latent states across trials, the independent-mission limits are invalid. Require independent scenario blocks and a separately frozen cluster analysis before making an inferential claim.

**Decision.** Within a hardware design, recommend P6 over P2 only when the matched envelope holds, all hard constraints pass, the lower limit for J(P6) is at least 0.95 and the lower paired difference is strictly positive across the entire predeclared uncertainty set. Require independent justification of the defect model or a conservative policy-specific bound that also clears the target. If the inputs, bounds or scenarios are incomplete, report the comparison as unresolved. A numerical pass applies only to its model. Hardware qualification is outside V5.0.

**Resources.** For each policy publish reserved, mean consumed, maximum observed and analytically enforced limits separately. Show the mean of the worst 5% of energy and elapsed-time outcomes, using fractional weight at ties. Include refused, expired and aborted missions. Report the nondominated set over joint success, mass, energy, time and repair burden. No weighted ranking without a justified conversion rule.

## 6. Output contract and review

An event record contains run and scenario IDs, policy, hardware, time, slot, parent, event type, cause scope, known observations, decision, balances before and after, transfer ID, donor, stock in transit, stage duration, load, verifier outcomes and final disposition. Store evaluator truth separately. A mission record includes K, B, H, J indicator, expiry reason, achieved repair capacity, attempted and completed actions, costs and peak demand.

Publish the frozen inputs, revision identifiers, validation log, one result row per policy–hardware–scenario cell, uncertainty calculations, trace examples and every infeasibility reason. Preserve V4 reference files. V5.1 begins with the clock, ancestry and conservation tests. No implementation, field trial, hardware operation or release is authorized by this document.
