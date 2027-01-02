# Phase 22 · One conditional replacement

Freeze the code, inputs and plan before sampling. Use seed 62200 for tests and 62201 once for the exploratory comparison. Reproduce from a clean checkout. Keep the [Phase 21](../phase21/README.md) scenarios, six response profiles and two G6 penalties. Report every case.

## Actions

1. Control uses Phase 21 unchanged.
2. G2-only commits one replacement on the binary path if all four G2 slots ran and exactly one failed to release. The original parent makes one new child in a third shift. A missing workshop or power outage cannot be repaired this way.
3. Adaptive uses the same G2 decision. If the slot remains unspent, apply the same rule at G3 across all eight scheduled builds. A failed replacement spends the slot. No second attempt and no action on a three-child path.

Use observed releases only. No access to latent quality, future outages or response profile. Keep the actual parent's inheritance, current generation multiplier, power, verifier references and bank selection. For the replacement use the independent private build, defect, inheritance and vote draws of the retired last G6 slot. Apply the same response curve as the missed slot. This assumes a new build can clear a transient failure. Permanent local faults beyond the shared state remain unmodeled. Any defective release still fails the mission. Commission once after the generation, counting only actual releases.

## Budget

Move one of 64 G6 slots forward only on a paid path. Keep 126 total planned builds, including the rejected build. Retire the original last terminal regardless of replacement success. Increase the moved slot's planned yield to 99.95% by debiting equal effort from the remaining 63 terminal slots. Pay the steeper log penalty on the whole revised G6 debit when applicable. No refund from the rejected build. The original 100 kg founder, two clearance modules, 50 g total isolation and 66.54 kWh activation and reset budget stay fixed. Assume the site can supply the moved slot early at the same parent without an additional transport charge.

Keep two founder shifts at 14,400/13 hours apiece so the original third-child choice stays available. On the binary path allow 11 more sequential build shifts including one replacement. Synchronize each downstream generation after all parent clearances. Reserve 20 h once for a reset, 2.5 h per parent even with one serial station at G4–G6, and 6 h for module startup. The resulting worst finish is 14,321.885 h. The simulator reuses the binary service decisions because all scheduled builds fit for every supported service mode and both reset durations. Retain Phase 21 timing for the three-child path. Additional queueing, line reconfiguration and wear beyond these allowances need validation.

## Estimation

Use Python 3.12 and the pinned packages. Sample 400 blocks of 2,500 potential missions per scenario with shared draws across designs. A success requires 50 conforming G6 probes by 14,400 h and zero defective releases. Use one million no-shock outcomes per scenario and 200,000 per boundary and duration assigned by row modulo five. Use the same seven workshop models and six clearance designs as Phase 21, including the secondary adverse reset calculation. Apply exact Clopper–Pearson tails at 0.05 / (2 × 5 × 3 × 12 × 11 × 4) = 0.05 / 15,840. This union bound allows paired draws. Use nonnegative history weights and minimize over the eight-state outage polytope separately for each endpoint. Lower ≥ 0.95 passes, upper < 0.95 is below, otherwise inconclusive. Assess each rule across all 2,520 cases. These intervals cover simulation uncertainty under the model.

Save ordered SHA-256 outcome digests. Each mission uses 54 bytes, low bit first, nesting penalty, profile, policy, duration (0/1/20 h) and mode (two/one/mixed/island) in plan order. Retain descriptive matched counts for no shock and two regular stations. Wins and losses compare each intervention to the control. Check all reported endpoints with separate beta quantiles, closed-form history weights and linear programs.
