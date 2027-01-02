# V6 phase 2 · Persistence and G3 reassignment

[Inputs](phase2-plan.json) · [Parent experiment](PROTOCOL.md)

## Questions and controls

1. At unchanged marginal fault rates, how often does a bad reference persist into the next generation? How do repeated defective releases and mission success change?
2. What does flexible G3 assignment buy over a fixed three-child schedule? At what tested prices does the estimated advantage disappear?

Freeze the pilot's five-voter AB, no-recovery choice. Keep the original shared correlation matrix, budgets, success criterion and 126 reservations. Run the pilot routing rule as a bridge and its AA counterpart as a verifier control. Compare the new assignments to **both** binary AB and fixed three-child AB. Use 200,000 new synthetic missions per environment, paired across designs, costs and environments. No reselection or optimization on these draws. Seed 60321 is disjoint from pilot training and checking.

## Persistence

Use stationary Gaussian AR(1) states. Draw G1 from the pilot joint law. Each subsequent state is ρ times the preceding state plus √(1−ρ²) times a fresh innovation with the same covariance. Carry all five drivers at ρ = 0, 0.5, 0.9 or 1. At 1, repeat the initial environment exactly. These are latent coefficients, not binary fault correlations. The component-wise vote, manufacturing and candidate defect uniforms remain fresh.

Also run ρ = 0.9 on the two reference drivers alone. Project the independent Gaussian innovations onto the span of the two reference rows of the pilot Cholesky factor. Persist that projection and redraw the orthogonal component. This preserves contemporaneous covariance and keeps the residuals of power, depot and yield given the references fresh. Those three signals inherit some persistence through their association with the references.

Count potential adjacent bad-reference pairs even if no parent survived. Separately count missions releasing defectives in multiple generations. Repeated power cuts can cluster in missions already lost. Interpret marginal success alongside repeated failures.

## Price of flexibility

Fix the eight G3 slots to the six G2 parents in two rounds, indexed from zero. The first two parents own a second slot. Fixed routing leaves orphaned slots empty. Flexible routing keeps surviving assignments, then offers orphaned slots in index order to the spare second shifts of surviving parents. All resources and durations are observed before admission. Extinct and unpowered fleets issue no requests. Over-limit offers leave the spare available. No future build or verifier outcome is visible. Each shift serves at most one slot. This preserves slot identities, whereas the pilot compacts the available G3 positions.

Charge setup whether used or not. Divide the effort charge evenly among nine G1/G2 reservations using the original prevention curve. Cross the four setup costs with four transfer scales. A redirected slot at scale s uses 0.65s kg, 300s kWh and s times (15 hours at 20 kW plus uniform handoff delay from 0 to 12 hours). Use a separate random stream by block and potential slot. Check mass, energy, power and shift time before committing. Charge only admitted transfers, including builds that subsequently fail. Assume parallel transfers in distinct workshops. These are hypothetical prices, not measurements. No transfer draws affect the pilot random stream.

## Reporting

Publish every cell, including joint successes, shortages, defective releases, denial counts and total resource charges. Compare every priced design against both matched controls within environment. Compare pilot AB with pilot AA within environment and pilot AB with its fresh-environment counterpart across environments. For each paired contrast, bound wins and losses separately with exact binomial tails and subtract opposite endpoints. Allocate 0.05 across four tails per contrast for simultaneous two-sided coverage of at least 95% across the full family. Other counts are descriptive. Do not interpolate a physical break-even price from the grid.
