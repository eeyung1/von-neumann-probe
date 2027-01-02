# Phase 22 · Can one replacement prevent a G2 shortfall?

**Both replacement rules cleared all 2,520 modeled cases.** Reserving the replacement for G2 gave a minimum simultaneous lower bound of **96.8419%**. Allowing G3 to use it if G2 had already succeeded raised that floor to **96.9987%**. The matched control fell below target in two cases. The improvement assumes a parent workshop can start a new build locally after a failed release.

[Protocol committed before sampling](https://github.com/eeyung1/von-neumann-probe/tree/f24005db524d319ab58df1a2205ab58481ff5c15/research/v6/phase22) · [Input hashes](lock.json) · [Simulator](../../../simulator/v6/phase22/retry.py) · [Counts and ordered digests](counts.json) · [All cases](grid.csv) · [Independent calculation](audit.py)

## Decision and cost

A binary continuation needs all four G2 children. Losing one leaves room for just 48 terminals. We tested a new build by the same parent after a single failed release. The rule requires all scheduled slots in the generation to have run. It cannot rescue a workshop outage that prevented builds from starting. It cannot replace a released child whose defect went undetected. Any defective release still ends mission success.

| Rule | Pass | Inconclusive | Below | Minimum lower bound | Minimum with adverse reset assignment |
|---|---:|---:|---:|---:|---:|
| Phase 21 control on fresh draws | 2,494 | 24 | 2 | 94.7912% | 94.7713% |
| One G2 replacement | 2,520 | 0 | 0 | 96.8419% | 96.8300% |
| One replacement at G2 or G3 | 2,520 | 0 | 0 | 96.9987% | 96.9874% |

Each policy spans five scenarios, six generation-response profiles, two G6 penalties, seven workshop models and six clearance designs. The adverse calculation lets slow and failed resets concentrate on otherwise successful missions. It uses the [Phase 20 bound](../phase20/README.md). The target is a simultaneous lower bound of 95% for at least 50 conforming G6 terminals by hour 14,400 with no defective releases.

The adaptive rule uses G2 first. If the replacement is still available, G3 may use it after exactly one failed release among eight attempts. Both rules keep the selective three-child path unchanged. The decision uses observed releases and remaining capacity. It never uses future draws, the true production response or hidden defect labels.

| Budget item | How the binary path pays |
|---|---|
| Build slots | Move the last G6 slot forward. Count the failed original and the replacement, leaving 63 G6 slots and 126 total. A failed replacement also spends the slot. |
| Prevention | Move another 3.338010 effort units from the remaining 63 slots to the replacement. Total effort stays at 183.883430. The retry shares the missed slot's response and generation conditions. |
| Terminal yield | On paid paths nominal G6 yield falls from 98.5918% to 98.5152% with the planned penalty or from 98.3817% to 98.2800% with the steeper penalty. |
| Time | Two founder shifts at 14,400/13 h, 11 subsequent shifts at 1,085.5 h, 140 h of serial clearances, 6 h of startup and one 20 h reset total 14,321.885 h. About 78.115 h remain. |
| Hardware and energy | Retain the 100 kg founder including 50 g isolation, two 16-line modules, 25 kW local limit and 66.54 kWh activation and reset allowance. The replacement uses a full build allocation at the original parent. |

## What changed in the stress grid?

| Scenario | Control minimum | G2 minimum | Adaptive minimum |
|---|---:|---:|---:|
| Nominal | 95.2610% | 97.3038% | 97.4605% |
| Degraded | 94.7912% | 96.8419% | 96.9987% |
| Severe | 95.7781% | 97.8628% | 98.0297% |
| Common | 95.6510% | 97.7279% | 97.8940% |
| Expensive transfers | 95.2182% | 97.2853% | 97.4510% |

Both designs moved the weakest case from missing G2 protection to missing G3 protection. The lowest adaptive estimate was **97.0661%** with simultaneous interval **96.9987%–97.1321%** under degraded conditions, the steeper terminal penalty and combined workshop and clearance stresses.

The adaptive lower endpoint exceeded the matched control upper endpoint by at least 1.80 percentage points in every case. Its point estimate also exceeded G2-only in all cases, but its lower endpoint exceeded the G2-only upper endpoint in just 934 of 2,520 comparisons. The latter check is conservative. These data support keeping G2-only as a simpler alternative.

### What a replacement can cost

For the degraded scenario with missing G3 gains and steeper G6 penalty, one million paired no-shock missions with two regular stations gave the following counts. This diagnostic excludes outage weighting.

| Rule | Attempts | Replacements released | Missions rescued | Prior successes lost | Total successes |
|---|---:|---:|---:|---:|---:|
| Control | 0 | 0 | 0 | 0 | 957,128 |
| G2 only | 19,398 | 19,289 | 18,969 | 0 | 976,097 |
| G2 or G3 | 85,211 | 84,485 | 20,547 | 21 | 977,654 |

Using the reserve at G3 required 65,813 additional attempts for a net 1,557 additional successes in this comparison. A mission missing one G3 child can still deliver 50 terminals without intervention. Spending the slot and reducing terminal protection can therefore lose a mission. G2-only intervenes when the binary path already falls short.

## Reproduce

Use Python 3.12 and the [pinned packages](../requirements.txt) from the repository root.

```sh
python3 -B -m unittest tests.v6.test_phase22 tests.v6.test_phase22_evidence
python3 -B -m research.v6.phase22.audit
OPENBLAS_NUM_THREADS=1 python3 -B -m research.v6.phase22.study check --workers 8
```

Seed 62201 supplies one million potential missions per scenario, shared across profiles, policies, timings and clearance modes. The five million scenario evaluations cannot be pooled as independent missions. The [protocol](PROTOCOL.md) defines the timing strata, paired digests and 0.05/15,840 exact binomial tail. The audit checks the full CSV against separate beta quantiles, closed-form shock weights and 34,560 eight-state linear programs. The replay checks counts, paired differences and the order of outcomes. The previous frozen experiments are unchanged.

## Physical review

The model moves a budgeted slot in time. The parent must actually have material, power and tooling available at the earlier boundary. No mass is available for another carrier. The timing bound assumes the existing line can run a third consecutive shift and that the extra handling, cleanup and reconfiguration fit the remaining time. A common generation multiplier, shared references and the actual parent's defect inheritance still apply. A persistent tooling or material fault could defeat both attempts more often than the independent per-slot draws imply.

Measure replacement success conditional on the original rejection cause, turnaround time, extra consumables, local inventory, simultaneous power demand and downstream yield. Test G2 first because the added G3 option uses substantially more replacement attempts. Keep the [physical review](../phase18/PHYSICAL-REVIEW.md) open. These results model conditional fleet operation at equipped sites.
