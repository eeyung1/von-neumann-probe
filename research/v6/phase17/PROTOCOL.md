# Phase 17 · Final simulation confirmation protocol

Freeze this protocol, plan, source hashes and runner on the research branch before sampling. Seed 61701 is reserved for this experiment. Execute once, then verify by deterministic replay. Use no interim decisions, seed substitutions, arm changes or additional samples. Report every scenario, including failures.

## Candidate

Retain the [Phase 15 primary design](../phase15/README.md). The 100 kg founder ledger includes 50 g of isolation. Reserve 500 Wh from the one-time 66.54 kWh allowance. Start one production line, order both reserves after G1, charge 2 kWh per ordinary attempt and 4 kWh per reserve. Use 99.5% activation, zero extra delay, 99% retention, the selective third child and no Phase 16 intervention. In expensive transfers only, use the 5 kW return over 54.675 hours at G3 and G6. Keep all deadlines, clearance capacity, inspection rules and terminal outage constraints.

## Independent draws

Run 2,000,000 potential missions per scenario, in 2,500-row blocks on Python 3.12 with the pinned dependencies. Draw independent 0.001 workshop shocks at each of five boundaries using the Phase 11 event stream. Charge one restart on the first shock. Use an independent restart draw with 99% success and apply one hour of downtime at the actual boundary. Failed restart or multiple shocks cause failure. This directly samples shock histories. Phase 15 instead integrated their probabilities. Reuse draws across scenarios and the four conditional G6 clearance modes. Do not pool rows across scenarios.

Save mode counts, shock counts, peak reserved energy and a per-scenario SHA-256 digest of ordered outcomes. Encode one row as three bytes in mission order, with five low bits for G1–G5 shocks, a restart-success indicator for exactly one shock, and four low bits for joint success in plan mode order. These digests attest outcome order on replay. They do not archive every latent draw.

## Decision

Success requires at least 50 conforming G6 terminals by hour 14,400 and no defective release in any generation. Apply exact one-sided Clopper–Pearson tails of 0.05/40 to five scenarios × four modes × two endpoints. Minimize conditional rates and each set of endpoints separately over the Phase 10 outage distributions at d = 0.01, λ = 0.01 and q = 0.003. Pass only if every lower bound is at least 0.95. A scenario with upper bound below 0.95 is below target. Otherwise a non-pass is inconclusive.

Also report the stronger clearance stress at d = 0.03, λ = 0.05 and q = 0.01 on the same bounds. Separately test concentration of restart failures by subtracting the full probability of a single shock and failed restart from each primary lower bound. This conservative sensitivity allows the existing failures to move onto useful missions while holding the single-shock rate and marginal restart failure fixed. Neither sensitivity changes the primary decision. Physical calibration and independent review remain separate.
