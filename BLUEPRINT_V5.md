# Von Neumann Probe V5.0
## Adaptive replication, partial recovery and resource limits

**Research question.** When does saving a failed branch improve the chance of producing at least 50 working generation-six probes without a single defective release, compared with spending the same resources on prevention?

**Decision.** Use seven protected builds as the nominal prevention comparator. Test the value of restoring 2, 4, 8 or 16 terminal positions after one generation-two failure. Retain hardware C as the reference for accounting and compare A, B and C. No policy has established physical feasibility or satisfied the full mission requirement.

This specification freezes the definitions for the next experiment. The calculations below are analytical checks. The event simulator and held-out evaluation are future work. The [experiment protocol](research/v5/PROTOCOL.md) and [machine-readable study plan](research/v5/study.json) specify the comparisons and evidence requirements. The [V4 blueprint](BLUEPRINT_V4.md), [simulator](simulator/tree.py) and [frozen results](benchmarks/reference.json) remain at revision `961d159dfb964ab05765ed2ddaa7266e09f7d876`.

### 1. What counts as success?

The founder is node 1 at G0. Each released parent can produce at most two children in its assigned positions, numbered 2v and 2v+1. The tree has 126 non-founder slots and 64 G6 positions. A withheld or expired child has no descendants. A repair or replacement targets the original slot, with at most one release there. No extra terminal positions are created.

For policy π, let K count conforming G6 releases by the mission deadline, B indicate any defective release at any generation and H indicate compliance with all hard resource and scheduling limits. Define

    J(π) = Pπ(K ≥ 50 and no B and H).

The target is J ≥ 0.95. A defective intermediate release fails the mission even if every terminal probe looks sound. A policy permitting an overdraw is inadmissible even if the violation is rare. A refusal to release consumes resources but does not count as a defective release. Report K, B and violations separately as well as their joint outcome.

Use three distinct quantities throughout the study.

- **Nominal count probability** uses independent assigned yields and omits outages, defects and resource penalties.
- **Modelled mission probability** uses explicit time, stock, outage and verification processes.
- **Evidence bound** uses justified limits on uncertain events. A bound below 95% leaves the requirement unresolved. No physical reliability claim follows from a synthetic run.

### 2. Prevention and the price of reliability

Let yᵢ be the probability that an available slot produces a child on time in the analytical count model. For the path from the founder to slot i, excluding the founder and including i, let Lᵢ be the product of the yields on that path. Set L₁ = 1. Under independence,

    expected successful builds = Σᵢ Lᵢ
    expected attempts          = Σᵢ Lparent(i)
    reserved effort            = Σᵢ xᵢ
    expected consumed effort   = Σᵢ Lparent(i) xᵢ

The sums cover i = 2…127. In the event model, replace products by actual reach probabilities and charge additional actions individually. These formulas explain why equal sums of assigned yields do not preserve expected output.

For a reproducible sensitivity test only, use a baseline yield of 0.98 and a common effort coefficient β = 1 in arbitrary units.

    yᵢ(xᵢ) = 1 − 0.02 exp(−β xᵢ)
    xᵢ     = ln[0.02 / (1 − yᵢ)] / β

Use breadth-first slot ordinals 1…126, where ordinal i corresponds to node i+1. V4 protects ordinals 1…4 at h = 0.9995 and assigns p = 0.995 elsewhere. P1 and P2 protect n = 6 and n = 7 slots respectively. Keep ordinals n+1…62 at p. Assign each G6 slot the following yield to preserve planned effort exactly.

    y₆(n) = 1 − 0.005 × 10^((n−4)/64)

| Policy | G6 yield | Reserved effort | Expected effort | Nominal P(K ≥ 50) |
|---|---:|---:|---:|---:|
| P0 · V4 hybrid | 99.500000% | 183.8834 | 181.4664 | 98.719015% |
| P1 · protect six | 99.462696% | 183.8834 | 181.9073 | 99.613385% |
| P2 · protect seven | 99.443013% | 183.8834 | 182.0244 | 99.630319% |

The first six slots are all G1 and G2 builds. Any one loss there leaves at most 48 terminals. Slot seven is the first G3 build. Equal planned effort applies only to the stated curve. It does not price material, labour, power, verifier capacity or transport. Before comparing physical costs, fit the baseline and coefficient by process, site and generation, or publish a sensitivity range with the unknowns called out.

### 3. Exact partial-recovery benchmark

**Eligibility E.** Both G1 builds succeed and exactly one of four G2 builds fails. Only one global opportunity is available. In the analytical comparison, all other outcomes are unaffected. A policy that spends resources on other cases must log those costs in the event study.

    P(E) = h⁴ p² [2(1−h)/h + 2(1−p)/p] = 0.0109186556249206

Let m be the terminal capacity restored on success. An intervention may restore a functional G2 node with a restricted production plan. It must still meet its declared conformance criteria. Releasing an unsafe or unverified probe cannot count as partial recovery.

For m = 2ᵈ in {2, 4, 8, 16}, the restored node has one permitted child at each of the first 4−d levels, then normal binary branching for d levels. A permitted build succeeds with probability p. A blocked position consumes no attempt and cannot transfer its assumed yield. This particular tree shape matters. Other shapes with the same cap can give different probabilities.

Let Fⱼ(z) describe the terminal count from one live ancestor with j binary levels left. Let Gₘ describe the restored branch after a successful intervention.

    F₀(z) = z
    Fⱼ₊₁(z) = [1 − p + p Fⱼ(z)]²
    Gₘ(z) = 1 − p^(4−d) + p^(4−d) F_d(z)
    qₘ = sum of coefficients of z^50 through z^64 in F₄(z)³ Gₘ(z)

Define ηₘ as the probability, given E, that the intervention detects the failure, obtains resources, completes on time, correctly restores the prescribed capacity and passes verification. It excludes subsequent descendant outcomes, which enter qₘ. Use all eligible failures in its denominator, including undetected cases, refusals and missing stock. For this benchmark ηₘ is independent of later build outcomes. Let a₀ and a₂ be the P0 and P2 nominal probabilities.

    rₘ(ηₘ) = a₀ + P(E) ηₘ qₘ
    η*ₘ    = (a₂ − a₀) / [P(E) qₘ]

Equality ties P2. Strict improvement needs ηₘ above the break-even value.

| Terminal cap m | qₘ after successful intervention | Maximum nominal success | Break-even η*ₘ |
|---:|---:|---:|---:|
| 2 | 62.114454% | 99.397221% | 134.369685% · impossible |
| 4 | 87.299730% | 99.672211% | 95.605102% |
| 8 | 96.109661% | 99.768403% | 86.841421% |
| 16 | 99.913335% | 99.809934% | 83.535391% |

**Counterexample to automatic feasibility.** If only 95% of eligible cases have both accessible parts and adequate time, η₄ ≤ 0.95. Even perfect restoration on those cases yields at most 99.624551% nominal success, below P2's 99.630319%. For m = 8, the remaining conditional steps would need to succeed more than 91.4120% of the time at that same availability. These are illustrative gates, not measured rates.

This linear expression applies only to the single-opportunity benchmark. When recovery competes with a donor, alters deadlines, changes the early profile or shares hazards with descendants, compute the complete joint outcome. P6 cannot use P0's uplift coefficient.

### 4. A feasible action requires more than a resource total

V4 reserves 100 kg, 20,000 kWh and 50 days per slot. A parent works sequentially. The longest scheduled path takes 600 days. V5 keeps a hard 600-day mission deadline and charges transport and waiting inside it. A generation has a 100-day window. First and second child slots occupy the first and second 50-day windows respectively. Children start their own builds in the next generation window. Unused time cannot be banked across windows.

| Hardware | Nominal build mass | Energy left after build | Nominal repair cycles | Time left after those cycles |
|---|---:|---:|---:|---:|
| A | 99.98 kg | 1,627.78 kWh | 7 | 5.2 h |
| B | 95.00 kg | 691.54 kWh | 3 | 70.8 h |
| C | 97.50 kg | 1,161.54 kWh | 5 | 38.0 h |

Hold the V4 mass and power formulas fixed for the analytical controls. For each design of mass w kg the nominal energy left in kWh is 1,627.78 − 188 × (99.98 − w). The isolated cycle count is the smaller of the energy and time ratios rounded down. The event study must account for actual changes in prevention and inspection costs.

The [V4 repair stages](simulator/recovery.py) total 215 kWh and 16.4 h at the illustrative 25 kW limit. After a 45-day build, a single cycle leaves 103.6 h of the 120 h slack. With no delays the latest start is hour 1,183.6 of a 1,200-hour window. Add queueing, transport and any extra checks exactly once. The cycle already includes three hours of verification. A second verifier requires its own measured resource and dependency model. Reject any plan whose simultaneous loads exceed the shared supply at any instant.

**The source of each spare matters.** V4's 1.26 kg depot consists of 126 assigned 10 g kits before additional spares. It contains no demonstrated free repair stock. An approximately 1.3 kg pool is a separate hypothesis. A released kit must have a recorded source, availability time, condition and delivery cost. Neither an assumed kit nor a correct majority vote establishes that a damaged part is physically repairable.

**Transfer rule.** Track mass by material class, energy, part counts, deadlines, location, equipment and verifier state. For a transfer from a named sibling donor to the recovering slot, use only compatible unspent and uncommitted stock. Cap total outgoing and incoming transfers per slot at 30 kg and 6,000 kWh over its lifetime. Transfers cannot enlarge the combined reservation. Use the same limits for every hardware design. Reserve enough for outstanding donor obligations first.

    0 ≤ transfer ≤ min(donor free stock, remaining outbound cap, remaining inbound cap)
    donor after = donor before − transfer − dispatch cost
    received = transfer − loss in transit
    recipient after delivery = recipient before + received

All terms must be nonnegative. Charge dispatch only if separately affordable. Record stock in transit until delivery, waste on loss, and every transfer ID once. The receiving slot can draw on its balance plus net deliveries, subject to the original 100 kg and 20,000 kWh cumulative limits. Transfers can restore access to compatible stock but cannot raise either limit. A later sibling's unspent allocation is unavailable until released. Never spend a future balance or count the same kit twice. A full C replacement needs 97.50 kg, 18,838.46 kWh and 45 nominal build days before any additional delays. Even with all the materials on hand, the latest start for a nominal replacement is hour 120 of the slot, five days after opening. A failure detected at hour 120 leaves no time for extra dispatch or inspection beyond the nominal build. A surviving parent can supply only previously reserved stock within the shared budget. Exhaustion results in a hold or expiry.

**Limit on sibling-only recovery.** Under P0, G2 siblings have equal yields within each pair, h for the first pair and p for the second. Given E, a failure in the first child of its pair is therefore just as likely as one in the second. Only the second can receive stock from a completed sibling before its deadline. If every recovery requires such a transfer, ηₘ ≤ 0.5 even with perfect delivery and repair. This falls short of every break-even value above. A local reserve or a separately funded parent intervention can change this conclusion. P5 and P6 both allow local actions.

### 5. Decisions, dependence and defective releases

At each timestamp account for consumption, failures and outages first, then deliveries, completed checks and releases, then new allocations. A verified completion exactly at the deadline is allowed. No positive-duration action may start there. Break remaining ties by node ID. The policy sees sensor reports and available balances only. The evaluator alone sees hidden damage, future failures and ground truth.

    scheduled → building → inspection → verified release
                          ↘ hold → repair or replacement → independent inspection
                          ↘ expiry or quarantine → branch closed

A transfer funds an action. It cannot release a probe. Require a valid independent reference, completed checks and sufficient budget before release. Log any false acceptance as B. Classify a refusal to release a good candidate separately. Do not treat a voter disagreement or simultaneous wrong votes as an observed defective release.

**Two five-member checks.** Treat the proposed dual assessment as an experimental option. Record both sets of votes, their shared inputs and independent ground truth. A projected resource shortfall must fit within deliverable residual stock in every required material and energy category. Check arrival time and peak load separately. Even unanimous votes cannot clear a resource shortfall or demonstrate a measured false-accept rate.

Record first-attempt yield separately from recovery-inclusive slot yield. Preserve V4 as a count-only control. For event studies specify the initial process and explicitly remove any recovery already embedded in an input rate. If first-attempt rates cannot be identified, label the scenario synthetic and withhold claims of improvement over a measured baseline.

Draw shared states for batches, power, depot, reference and verifier faults at their declared scopes. For fixed opportunities that are independent conditional on a shared state C, the probability all fail is the average over C of the product of conditional failure probabilities. For adaptive actions, use the actual conditional sequence. Two verifiers sharing software or a reference can agree and both be wrong.

For a policy-specific conservative bound let S denote outage survival and A the joint count and resource event. For each possible release decision j, let Rⱼ indicate that it is reached and let uⱼ(history) bound conditional false release risk at that decision, including shared causes. For finite histories or an equivalent integral,

    Uπ = min(1, Σⱼ Eπ[1{Rⱼ} uⱼ(history) | S])
    J(π) ≥ P(S) max(0, Pπ(A | S) − Uπ).

Condition each risk ceiling on reaching that decision, its history and S. If only a marginal bound Vπ on any defective release is justified, use max(0, Pπ(A and S) − Vπ). Neither form assumes defect independence. Survival need not factor by generation. Use a direct joint estimate when S is ambiguous. Missing ceilings leave the bound unknown. The V4 five-bank allowance and its 95.0079% conditional result do not certify any V5 policy.

### 6. Review record

[Early protection](https://x.com/grok/status/2137943333016125641), [residual transfers](https://x.com/grok/status/2137944754411233763), [partial repair](https://x.com/grok/status/2137947050335441091) and [the latest feasibility claim](https://x.com/grok/status/2137949471870742753) motivated the tests. Copilot independently challenged effort accounting, recovery eligibility and defect exposure. Agreement between reviewers can check the algebra. Demonstrating that a repair works requires observations of damage, stock, access, completion and verification.
