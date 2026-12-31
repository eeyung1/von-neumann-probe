# Phase 10 proposal — isolated clearance power

Status: exploratory proposal, not a frozen protocol or validated result. Preserve Phase 9 references.

## External numerical review
Grok reported P(0)=0.950465, P(0.005)=0.950292, P(0.01)=0.950120 and a point-estimate crossing near q=0.01349. The definition of q must be supplied; it is not automatically Phase 9's lambda. The rounded slope is about -0.0345, giving a crossing near 0.01348. Independent SciPy beta quantile calculation for 952134/1000000 at one-sided alpha=0.00125 gives 0.9514851580042597. This is a conditional service-state bound, not a full mission bound. Phase 9 expensive-transfer independence lower bound is 0.949818, hence inconclusive. Do not treat the conditional count as a new independent simulation.

## Proposed experiment
Retain the five scenarios, 126 slots, 100 kg and 20000 kWh per slot, 25 kW workshop limit, 14400 h deadline, two 0.65 kg emergency modules, separate packs, six-hour startup and 16-workshop cap. Verify the reported 0.05 kg residual against the mass ledger. Propose independent contactors, optically isolated control and no shared electrical bus or ground; require a complete mass and energy ledger before claiming feasibility. Preserve fabrication outages and module startup failures. Distinguish regular/emergency dependence, common emergency shutdown, and additional system-wide blackout. Electrical isolation does not prove statistical independence.

First reproduce the Phase 9 baseline and conditional counts. Evaluate a zero-dependence case and residual-dependence sensitivity using the existing joint-state model, explicitly defining each parameter. Separately evaluate reduced common emergency shutdown marginal as a hypothetical design improvement, without assuming it is measured. Use simultaneous lower bounds on all five full mission probabilities. Freeze the next protocol, parameter grid and fresh seed before confirmation; no optional stopping. Require all five lower bounds >=0.95, resource compliance, and no defective releases in successful missions. Keep PR #2 draft and do not merge on this proposal alone.
