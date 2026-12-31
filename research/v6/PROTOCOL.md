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
