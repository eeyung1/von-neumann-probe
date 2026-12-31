# Phase 8 · Bayesian capacity forecasts and islanded clearance

[Design inputs](plan.json) · [Phase 7 uncertainty model](../phase7/PROTOCOL.md) · [Parent scenarios](../phase6-plan.json)

Keep the Phase 7 mission, five synthetic operating scenarios, one hot backup, 40 prior tests and the full continuous stress range. Use three separate streams for screening, direct confirmation and conditional stress confirmation. Commit the implementation, data manifest and selected policy before either confirmation seed is used. No changes to the five scenario definitions or post-confirmation policy search.

## Capacity and power

Reserve zero, one or two independently powered G6 clearance modules in the founder allocation. Each adds 0.65 kg, 300 kWh and 0.4 effort units, charged even if idle. Reject an overdraw of the 100 kg, 20,000 kWh or 25 kW limits. One module uses its own pack to start at 10 kW for six hours and then serve at most 16 clearances of 2.5 hours at 5 kW. Its maximum draw is 260 kWh. Retain the normal clearance energy allowance in workshop slots without crediting any savings. Per-module power and capacity are separate. Equipment cost, mass, lifetime and energy density are sensitivity assumptions.

At G6, fill empty positions in the two-server queue with any available emergency modules. Clear jobs in readiness order then workshop index. When two servers are available, send a job to the first available server, breaking ties in favor of the normal server. An emergency server stops after 16 jobs. Independent startup failure is 2% per module. In stress tests, one common event can disable all emergency controllers with probability 0 to 5%. This event is independent of regular station outages. These modules cannot restore generation power, fix a defective child or keep a failed fabrication workshop running.

## Decisions before launch

For k failures in 40 historical trials the uniform prior gives a Beta(k+1,41−k) posterior for the historical failure rate. Evaluate the median, 90th and 99th percentiles. Add 0.10 to each quantile, capped at one, to protect against understated current risk. This is a conservative decision rule, not a posterior distribution for forecast bias. Compute the largest probability that fewer than two clearance servers are available over the declared primary outage, coupling and common controller ranges. Trigger binary continuation at or above the chosen risk threshold (1%, 2.5% or 5%). Preserve the founder inspection and affordability gates. The controller sees historical tests only. It never sees realized station failures at G1.

## Selection and confirmation

Evaluate all 27 combinations on 25,000 potential missions per scenario. Maximize the smallest modeled joint success probability across all scenarios and the expanded range. Break ties by fewer modules, higher posterior quantile, then lower threshold. Record every screen score, including policies yielding the same actions. Select one policy. No repeat penalty enters this phase's absolute reliability objective. Report repeat missions separately.

Test the locked choice with one million direct missions per original scenario and 250,000 separate conditional draws per scenario. A success requires at least 50 conforming G6 probes within 14,400 hours and no defective releases at any stage. Reuse potential mission draws across scenarios and actions within each stage. Do not pool scenarios. Use Phase 6 PCG64 streams, plus stream 7 for emergency availability. The original scenarios have no extra primary outage or common controller loss.

The stress study forces the forecast trigger off and on. For each decision, replay G6 with two normal stations, one normal, one normal plus one emergency, and two emergency stations. With only one emergency and no normal station, the 16-job cap limits output to 32 terminals. No stations also implies failure. For each regular-station count, integrate emergency successes under independent module failures conditional on no common controller loss. Combine with the Phase 7 station probabilities and the binomial probability of reaching the forecast's integer trigger.

The trigger is monotone in historical risk. The success surface is separately affine in trigger probability, controller loss and coupling, and piecewise affine in primary outage with a kink at the backup outage rate. Check endpoints and that kink when interior. Find extrema separately for estimates and confidence surfaces. Use 90 one-sided exact binomial tails (five scenarios, nine probabilities, two tails), each at 0.05/90. Require the direct and worst-range simultaneous lower bounds to reach 95% in every scenario. An upper bound below 95% is evidence against the requirement. Otherwise a missed lower bound is inconclusive. No hardware qualification or external review is claimed.
