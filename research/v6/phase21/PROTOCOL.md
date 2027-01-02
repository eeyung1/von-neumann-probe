# Phase 21 · Uneven production response

This is a sensitivity study of the [Phase 20 candidate](../phase20/README.md). Keep the schedule, founder mass, module limits, inspection, resource debits and original clearance path fixed. No additional hardware, local start credit or prevention reallocation. Test whether averaging the realized G1–G4 response obscures the loss of protection at one generation.

## Design

Use the six [profiles](plan.json) at two terminal penalties. Each component r specifies the fraction of added log loss reduction achieved in one generation. For each slot with original loss L and planned loss C, use L × (C/L)^r. Full response delivers the entire planned gain. Uniform 75% and the four single-generation misses all average 75% across generations. The averages give each generation equal weight irrespective of slot count or effort. A miss restores the original loss at those slots. It does not force every build to fail. G5 stays unchanged.

At G6 use the same equation with r = 1 or 1.15, where C exceeds L. The extra 15% applies to the log loss increase at fixed spend. Both schedules still exceed the unprotected 98% nominal yield. Generation multipliers and all inspection errors still apply. Repeat topology selection when G1 outcomes change.

## Matched evaluation

Freeze this study on the research branch before using seed 62101. Use seed 62100 for tests only. Run 400 blocks of 2,500 potential missions per scenario with Python 3.12 and the pinned dependencies. Pair all scenarios and profiles using the Phase 20 stream construction. Save success counts and ordered SHA-256 digests. Pack each row into 18 bytes, low bit first, nesting penalty, profile, hours (0, 1, 20), then service mode (two, one, mixed, island) in plan order. Replay once from a clean checkout.

Apply the [Phase 18 grid](../phase18/plan.json) of seven workshop laws and six clearance designs. Use all one million rows for no shock and 200,000 at each boundary for each restart duration, assigned by row modulo five. Multiple shocks or failed recovery cannot succeed. Retain the independence assumptions of Phase 20. Report the separate lower bound allowing adverse assignment of reset outcomes within a single-shock boundary.

A mission needs 50 conforming G6 probes by hour 14,400 with no defective release. Use Clopper–Pearson tail 0.05 / (2 × 5 × 12 × 11 × 4) = 0.05 / 5280. Shared draws are covered by the union bound. Integrate shock histories and minimize each endpoint over the eight-state clearance polytope. Classify each primary cell by its unrounded bounds. Lower ≥ 95% passes, upper < 95% is below, otherwise inconclusive. Report all 2,520 cases, including any shortfalls. The adverse lower bound alone cannot prove a shortfall. This experiment does not replace the frozen Phase 20 decision or supply physical measurements.
