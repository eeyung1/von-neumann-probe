# V6 pilot 1 · A fixed-budget design and recovery comparison

This exploratory study asks which precommitted design has the highest worst-case joint success across two synthetic dependence models. The unit is a whole mission. Success requires at least 50 conforming G6 probes, zero defective releases in all generations, and compliance with every hard limit. No code controls equipment.

## Before sampling

1. Use the [declared inputs](plan.json), hardware C and identical resource ceilings. Compare 56 designs, with the same potential draws within each replicate across designs. Reuse V5 control calculations and costs. Changes to topology, timing and verification prevent direct numerical comparisons to V5.
2. Fit on 20,000 synthetic missions per dependence regime. Maximize the lower of the two sampled success rates. Break exact ties by lower effort debit, then design name. Check the locked choice and a fixed binary, five-member, same-lineage, no-recovery comparator on 100,000 separate development missions per regime. Keep the V5 evaluation namespace untouched.
3. Publish all training scores. Report paired wins, losses and uncertainty on the fresh draws. No post-check reselection. Report timing, stock, verification and power limitations even for losing designs. This is a development experiment without measured inputs or an external holdout.

## Capacity and prevention

Binary slots per generation are 2, 4, 8, 16, 32 and 64. The alternative uses 3, 6, 8, 16, 32 and 61. G1 builds run sequentially in the founder workshop. Every later generation has two sequential shifts per live parent. In the three-child design, assign up to eight G3 builds to surviving G2 parents in two rounds, one build per live parent per round. Other generations keep fixed ancestry. Omit three second-child terminal positions to preserve 126 reservations and external kit assignments. A lost G1 branch can therefore be covered by the other two. This requires routing flexibility, which remains an assumption.

The 14,400-hour mission is split into 12 or 13 equal shifts. Each slot retains V5's ceilings of 100 kg, 20,000 kWh and 25 kW. No simultaneous actions in one parent workshop. Within each allocation, the depot reserve is carved out of available slack and can be claimed only once across all workshops. The two inspection sets have three or five voters each. AA shares a reference, AB uses two lineages whose faults may still be dependent. Charge the extra mass, time, energy and prevention displacement in the input file.

Retain the V5 P2 total planned effort and seven initially protected ordinals. Price the shifted generation boundaries by recomputing the terminal effort. Divide the design debit evenly over G1 and G2. It is paid even on missions with no intervention. These are dimensionless sensitivity charges. Real resource conversion, transport, failure rates, workshop construction, topology switching costs and verifier independence require evidence.

## What a mission samples

The generator uses NumPy's default PCG64 with the phase seed and block index. Each generation gets a fresh vector of five standard normals, multiplied by the Cholesky factor of the identity or the declared matrix, then mapped through the standard normal CDF. These are **latent** correlations. The independent regime still shares each generation's environment among siblings and AA still shares one reference. The regimes reuse the underlying normals. Replicates match potential draws by generation and slot index across policies, including unused positions.

- Low uniforms trigger a generation-wide power outage, a depot outage, a high manufacturing loss multiplier (1.5 minus the yield uniform), or a permissive A or B reference. Power loss stops that generation. Depot loss blocks deliveries only. Multiply each priced manufacturing loss by the common multiplier.
- Each completed build has a separate candidate defect draw. Both inspection banks must accept. A permissive reference always accepts. Otherwise apply the exact binomial majority error probability to an independent uniform per bank. A released defective can reproduce but immediately disqualifies the mission. Individual defects and voter errors do not persist across generations.
- Only G1 and G2 manufacturing failures can claim a repair. Conditional failure time is uniform within 1,077 fabrication hours. Detection delay, transit duration and salvage fraction are independent uniforms on the declared intervals. Assume the dispatcher observes all three at detection. It orders claims by detection time within the generation, breaking ties by slot index. One carrier serializes deliveries. Each workshop waits for detection, the queue and delivery, then repairs and resumes the remaining work. A failed attempt consumes its full charge. Verification follows a successful repair.

For failure hour h and salvage fraction η, replacement mass m is 2(h/1077)(1−η) kg. The repair requires 0.01 + m kg and 185 + 200m + transit hours × 1 kW in kWh. Round up the larger resource requirement in 0.65 kg and 300 kWh units. A unit is indivisible and spent once. A request is denied first for unavailable depot, then stock, then time. A policy with no reserve records all requests as stock denials. The shift must fit a full nominal build including inspection plus detection delay, wait, transit, 13.4 repair hours and 200m/25 hours of rework. Denied requests spend nothing. Every feasible request is served once, before observing repair success or inspection. Failed or abandoned slots never restart.

This model uses scalar capacity bounds per slot and an aggregate reserve. It does not reproduce the V5 material-class ledger. It assumes dedicated parent workshops, no power sharing between them, no carrier return time, and no propagation of lateness beyond the shift. The additional verifier cost and salvage law are hypotheses.

## Selection and check

Write C(r,d) for the training success count in regime r under policy d. Select exactly one binary x(d) and maximize integer t subject to t ≤ Σ C(r,d)x(d) for every regime. In implementation, maximize 57t minus the rank of the selected policy in ascending (debit, name) order. Check the solver against complete enumeration before using the second seed. This is a finite-policy sample-average master with simulated recourse. It cannot optimize arbitrary adaptive decisions within a mission.

On the fresh draws, count wins when only the selected policy succeeds and losses when only the comparator succeeds. Divide their difference by the number of missions. For each regime, use V5's one-sided exact binomial bounds for selected success, wins and losses. Each tail uses 0.05/6, giving at least 95% simultaneous coverage by Bonferroni. Subtract the upper loss bound from the lower win bound. This accounts for sampling uncertainty conditional on the specified simulator. It gives no guarantee for other distributions or hardware.
