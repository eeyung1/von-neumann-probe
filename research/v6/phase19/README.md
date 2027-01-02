# Phase 19 · Protect early production and arm clearance locally

**Moving prevention effort to G1–G4 cleared all 210 modeled stress cases.** Adding a local start command also passed all 210, even when it rescued no shared failures. Production protection therefore warrants evaluation on its own. The extra clearance benefit depends on how often the existing isolated controllers can bypass a common command failure.

[Design and statistics](METHOD.md) · [Pilot](pilot.json) · [Held-out plan](plan.json) · [Full comparison](grid.csv) · [Matched counts](counts.json) · [Simulator](../../../simulator/v6/phase19/engine.py) · [Tests](../../../tests/v6/test_phase19.py)

## Matched results

Each comparison spans five scenarios × seven workshop outage models × six clearance models from [Phase 18](../phase18/README.md). All rows use the same fresh potential missions. The pass criterion is a simultaneous lower bound of at least 95% for delivering 50 conforming G6 probes by hour 14,400 with zero defective releases.

| Design | Pass | Inconclusive | Below | Lowest lower bound |
|---|---:|---:|---:|---:|
| Original on fresh draws | 172 | 18 | 20 | 94.5776% |
| Earlier production protection | 210 | 0 | 0 | 95.2370% |
| Protection and local control, zero coverage | 210 | 0 | 0 | 95.2368% |
| Protection and local control, 50% coverage | 210 | 0 | 0 | 95.3680% |
| Protection and local control, full coverage | 210 | 0 | 0 | 95.4993% |

The 50% coverage design was weakest under degraded conditions with both combined stresses. The estimate was **95.4232%** with simultaneous interval **95.3680%–95.4779%**. Production protection alone improved the estimate in every cell. The smallest difference between its lower endpoint and the original upper endpoint in the same cell was 0.5414 percentage points. Local control at 50% coverage had a clear additional advantage over production alone by that same conservative endpoint comparison in 57 of the 210 cells. Its value was concentrated in the harder clearance cases.

### Combined workshop and clearance stresses

| Scenario | Original lower | Production only lower | With 50% local coverage lower |
|---|---:|---:|---:|
| Nominal | 95.0484% | 95.7101% | 95.7110% |
| Degraded | 94.5776% | 95.2370% | 95.3680% |
| Severe | 95.5680% | 96.2317% | 96.3680% |
| Common | 95.4463% | 96.1095% | 96.2456% |
| Expensive transfers | 94.9718% | 95.6676% | 95.7995% |

The combined case has a 0.002 shock probability per boundary, lag-one correlation 0.5, 90% conditional recovery and 25% of successful resets taking 20 hours. The clearance parameters are d = 0.05, λ = 0.10 and q = 0.02. In degraded conditions the worst-case probability of insufficient clearance service alone falls from 0.424064% to 0.290432% if half of common command losses can be bypassed. That is a modeled effect of the fallback, separate from production success.

## Why the change helps and what it costs

Early production failures remove whole branches. The selected allocation raises planned G1–G4 yield to the existing 99.95% protection level. The model pays for it with lower G6 yield. In the degraded, no-shock, two-regular-station comparison, production protection alone rescued 14,029 of two million missions while losing 836 that had succeeded under the original policy. The net gain was 13,193 missions.

The comparison keeps the 100 kg founder, 66.54 kWh activation and restart allowance, 50 g total isolation, 126 slots, 25 kW local limit and total prevention effort unchanged. Local arming costs 0.5 kWh per module from its own 300 kWh allocation. It also costs 0.4 prevention units across both paths. The 500 Wh workshop restart is accounted separately. Read the [ledger and fallback assumptions](METHOD.md) before interpreting the clearance improvement.

## Reproduce

Use Python 3.12 and [pinned dependencies](../requirements.txt) from the repository root.

```sh
python3 -B -m unittest tests.v6.test_phase19
python3 -B -m research.v6.phase19.audit
OPENBLAS_NUM_THREADS=1 python3 -B -m research.v6.phase19.pilot
OPENBLAS_NUM_THREADS=1 python3 -B -m research.v6.phase19.sample check --workers 6
```

The screen used 50,000 paired missions per scenario. The evaluation used two million fresh potential missions per scenario. The audit checks 1,050 rows, including the original policy and sensitivities, against independently constructed LP objectives and binomial endpoints. Counts and ordered digests are retained. Neither previous confirmation was rerun.

## Review decision

These results support retaining early protection as a candidate. They do not establish that the assumed effort-to-yield curve is achievable over this many early slots. Test that curve and the resulting terminal yield penalty on independent builds. For the clearance option, measure fallback coverage specifically when the shared command is lost, and check missed timing, spurious starts, controller mass, power and simultaneous loads. If local logic needs added mass, the current design has no mass margin.

The [independent physical review](../phase18/PHYSICAL-REVIEW.md) remains open. The model assumes a site with equipment and power to activate production lines. Passing this stress grid does not demonstrate autonomous replication.
