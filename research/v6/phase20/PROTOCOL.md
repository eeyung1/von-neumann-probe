# Phase 20 · Confirm early protection without local clearance credit

Freeze the plan, code and input hashes on the branch before sampling. Use seed 62001 once, then reproduce the same outcomes in a clean checkout. No interim selection, replacements, extensions or early stopping. Seed 62000 is for tests only.

## Primary question

Does [Phase 19 production protection](../phase19/METHOD.md) alone pass all 210 [Phase 18 stress cases](../phase18/plan.json)? Use G1–G4 protection, the original command path, no local arming and no new resources. Retain 100 kg including 50 g total isolation, two 16-line modules, 66.54 kWh activation and restart budget and the existing transfer schedule. Pay the full G6 prevention debit in every case. A mission needs 50 conforming G6 probes by hour 14,400 and zero defective releases.

## Matched sensitivity

Let r denote the fraction of the **additional log loss reduction** delivered at each G1–G4 slot. For original loss L and protected loss C the new nominal loss is L × (C/L)^r. The same random generation multiplier still acts on it. The primary is r = 1. Report r = 0.875, 0.75, 0.625, 0.5, 0.25 and 0 on identical potential missions. At zero the early gains disappear but G6 still pays the full price. Keep G5 unchanged. Re-evaluate topology and commissioning when builds change. The sensitivity grid does not replace the primary or assume monotonic mission success.

## Sampling and decision

Use Python 3.12 and the [pinned versions](../requirements.txt). Run 800 blocks of 2,500 potential missions per scenario with the Phase 19 stream construction. Share draws across scenarios, responses, durations and clearance modes. Never pool them. Use all two million missions for no shock. Assign boundary 1 + (zero-based row modulo 5) within block, giving 400,000 per boundary for each of the 1 h and 20 h restart strata. Use the seven Phase 18 shock laws. Multiple shocks or failed recovery contribute zero. Assume shock histories and clearance states are exogenous to build outcomes.

Apply exact binomial bounds with tail 0.05 / (2 × 5 scenarios × 7 responses × 11 strata × 4 modes) = 0.05 / 3080. The union bound covers the family under pairing. Combine endpoints with nonnegative shock weights, then minimize each surface separately over the eight-state clearance polytope for each of the six designs. All 1,470 results are functions of the same bounded cells. Report pass if lower ≥ 0.95, below if upper < 0.95 and inconclusive otherwise, using unrounded values. Require every primary cell to pass. Check with separate beta quantiles, closed-form shock weights and linear programs.

Save counts and one SHA-256 outcome digest per scenario. Each mission contributes 84 bits in plan response order, then 0/1/20 h, then two/one/mixed/island. Pack low bit first, zero-pad to 11 bytes per mission and concatenate in block order. This verifies ordered outcomes on replay. Physical calibration and independent engineering review remain open regardless of the result.
