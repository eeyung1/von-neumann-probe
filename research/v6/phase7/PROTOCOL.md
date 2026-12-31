# Phase 7 protocol · One hot backup and a 5% decision threshold

[Study plan](plan.json) · [Five operating scenarios](../phase6-plan.json) · [Phase 6 findings](../PHASE6.md)

## Freeze and decision

The one-hot policy is fixed from a Phase 6 exploratory comparison. No retraining or cutoff search. Commit the policy, simulator, scenarios, seeds, sample sizes and decision rules before evaluating either new seed. Reuse neither selection nor diagnostic draws. This is a synthetic confirmation. The operating distributions have no independent hardware calibration.

Use exactly the Phase 6 dynamic verifier, G3 carrier and G6 reassignment model. One hot backup, no standby, 98.65 kg and 19,333.46 kWh in the founder slot. Use the posterior mean (failed readiness tests + 1)/42. When both early children pass, continue with binary branching if the forecast reaches 5% or the round trip is unaffordable. With 40 tests, at least two failures trigger the forecast. Failed early builds and unaffordable transfers obey the original decision rule. The paired comparator is the Phase 5 policy on the same hardware with the forecast trigger disabled. It retains the affordability check.

For each original scenario, use 1,000,000 new paired missions. No early stopping. Success requires 50 conforming G6 probes by hour 14,400 and zero defective releases in all generations. Track shortages and defects with overlap, repeated releases and the frequency of binary decisions. Report paired gains. Do not pool scenarios. Use the Phase 6 deterministic PCG64 draw order and block addressing, including streams 4–6. Use separate seeds for the direct confirmation and the conditional stress study. Reuse underlying draws within each stage for paired contrasts.

## Continuous sensitivity range

These are proposed sensitivity limits. They do not represent measured tolerances. Keep the actual backup outage probability p of each scenario. The historical tests sample a shifted outage probability q = clip(p + b, 0, 1), with bias b from −0.10 to +0.10. Tests are independent of mission outcomes. The controller does not know b. The probability of a forecast trigger is

$$
t(q) = 1-(1-q)^{40}-40q(1-q)^{39}.
$$

Phase 6 common shocks only affect auxiliary units. With exactly one hot module its marginal loss probability p is unchanged by their decomposition. To test a shared loss of service, add a G6 primary outage probability r from zero to 0.02. A fraction c from zero to one of draw pairs uses the same uniform for both station outages. The rest use independent uniforms. This preserves both marginal outage probabilities. The probability of losing both is

$$
z=(1-c)pr+c\min(p,r).
$$

Two, one and zero available stations have probabilities 1−p−r+z, p+r−2z and z. If both fail, no G6 job clears and the mission fails. One hot station can serve alone at the primary rate. Station draws are independent of generation power and previous stages. G4 and G5 retain the original model. Neither the added outage nor future test errors are visible in advance.

For each scenario use 250,000 new paired mission draws. Replay each with forecast trigger off and on and with one and two G6 stations. Force only the trigger and station count. Keep the checks on founder releases and affordability. This integrates out both independent random decisions without feeding the controller future information. If J(a,k) is conditional success for trigger a and k stations, compute

$$
J = \sum_{a=0}^1 t^a(1-t)^{1-a}
\big[(1-p-r+z)J(a,2) + (p+r-2z)J(a,1)\big].
$$

The same nonnegative weights apply to simultaneous conditional confidence bounds. For each scenario the extrema occur at bias and coupling endpoints and at outage endpoints or the kink r=p if interior. This follows from monotonicity of t and separate affinity in t, c and r on each side of that kink. Report worst results for bias alone, infrastructure alone and the combined range. No interpolation of a sampled grid is needed.

## Inference

Allocate 0.05 across 60 one-sided exact binomial tails. For each of five scenarios use two tails for direct success, one lower win and one upper loss limit for paired improvement, and eight tails for the four conditional probabilities. Use both beta quantiles and binomial-tail inversion. These bounds have simultaneous coverage of at least 95% within the model, without assuming independence between scenarios.

Require every direct lower bound and every worst combined-range lower bound to reach 0.95 to establish robust success. If any upper bound falls below 0.95, report evidence against the corresponding requirement. Otherwise a missed lower bound is inconclusive. Strict replacement additionally requires a positive lower paired gain in every original scenario. Exact policy ties cannot qualify as strict gains. Do not change the design in response to the outcome.
