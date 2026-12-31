# Phase 9 · Shared loss of clearance power

[Plan](plan.json) · [Parent design](../phase8/PROTOCOL.md) · [Scenario definitions](../phase6-plan.json)

## Fixed experiment

Keep Phase 8's selected two-module policy, budget, dispatch, inspection and five synthetic scenarios. Its trigger is always on, so the history bias has no effect. Success requires at least 50 conforming G6 probes by hour 14,400 and zero defective releases. Freeze the model, inputs and analysis before using seed 60901. No training, optional stopping or replacement policy. Retain the original Phase 8 record.

Run one million fresh potential missions per scenario in blocks of 2,500. Replay each block with the same draws in four final service states (two regular, one regular, mixed, two emergency). Use the Phase 8 founder gate in every state. A lone emergency module can clear only 16 workshops, yielding at most 32 children. Assign zero success to that state and to total loss. Reuse draws across scenarios. Never pool them. Keep generation-wide fabrication outages and all non-clearance draws unchanged.

## Two distinct sensitivity tests

**A. Dependence at fixed marginal rates.** Treat the existing common emergency shutdown as a loss of emergency service that may share a power cause with regular outages. Do not add another outage to this budget. Let p be the scenario backup outage probability, r the primary outage probability in [0, 0.02] and z the probability both fail, between pr and min(p,r) as in Phase 7. The probabilities of zero, one or two regular stations are z, p+r−2z and 1−p−r+z. Emergency common loss d ranges from 0 to 0.05. Conditional on avoiding that loss, each module independently fails startup with probability 0.02.

Mix the independent joint distribution with weight 1−λ and any joint distribution preserving these marginals with weight λ, from zero to one. Minimize success over that class. λ is a mixture weight, not a correlation coefficient. At λ=1, this permits any dependence of the emergency shutdown on the regular station count. No dependence on mission quality or module-specific startup draws is allowed.

For each success surface, check that the penalty of emergency loss is greatest with zero regular stations, next with one, and zero with two. Allocate the dependent part of d to those states in that order. Stop if the ordering fails. Since penalties are nonnegative the worst d is 0.05. When p is 0.15 or 0.40, z ≤ 0.02 and p+r−z ≥ 0.15. The entire zero-regular state can be covered by d, with the balance allocated to one regular. For p=0 only the single outage can matter and r ≤ 0.02. Consequently each endpoint score is affine in (r,z) for these scenarios. Evaluate all vertices of their feasible polygon. At each vertex success is affine in λ. Take the minimum of the lines, including when finding target crossings.

**B. Extra blackout.** Separately retain independent emergency shutdown as in Phase 8. Add an independent G6 clearance power cut with probability s from zero to 2% that disables all regular and emergency stations for that generation. This multiplies baseline success by 1−s. The range is a sensitivity assumption. Do not stack these two tests. Neither changes generation power loss, which is already simulated.

## Decision

Use simultaneous exact binomial bounds with tail probability 0.05/40 (five scenarios × four conditional rates × two tails). Nonnegative mixture weights give simultaneous bounds across both continuous tests. Minimize estimate, lower and upper surfaces separately. Pass at a lower bound of at least 95%, classify as below at an upper bound strictly under 95%, and otherwise mark inconclusive. Report the largest allowed λ and s for each surface. A null tolerance means the surface already falls short at independence. Check the dependence minima separately by linear programming. These are synthetic stress ranges and sampling intervals. No physical outage probability is inferred.
