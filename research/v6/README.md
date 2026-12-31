# V6 pilot 1 · Can an early spare branch absorb a failed build?

**The three-child schedule with two different verifier lineages scored 95.473% under shared faults.** The fixed binary comparator scored 92.625% on the same 100,000 synthetic missions. That is 2,848 more joint successes. Success means at least 50 conforming terminal probes and no defective release in any generation, within the modeled limits.

The comparison changes both topology and verification. The check cannot tell us how much of the gain came from each change. These are V6 development results under assumed distributions. They do not measure real reliability or establish an improvement over published V5 rates.

[Protocol](PROTOCOL.md) · [Inputs and seeds](plan.json) · [All counts and bounds](pilot.json) · [Simulator](../../simulator/v6) · [Tests](../../tests/v6)

## What changed

A binary fleet that loses one of four G2 builds can produce at most 48 terminals without recovery. In the alternative, three G1 parents can produce six G2 parents. Any four surviving G2 parents can fill the eight G3 positions. This covers even the loss of a whole G1 branch if the remaining builds succeed. The tradeoff is 61 terminal slots instead of 64, shorter shifts, and the assumption that workshops can redirect work in G3. Both schedules reserve 126 builds.

Two five-voter banks check each candidate. In AA, both banks use the same reference and can accept the same defect even with unanimous votes. In AB, each uses a different reference. The shared regime gives their latent fault variables a correlation of 0.60. This value is a sensitivity assumption.

## Selection on 20,000 missions per regime

A mixed-integer program selected one of 56 predeclared policies by maximizing the smaller success count across two regimes. Direct enumeration agreed. The seven three-child, five-voter AB policies all reached 19,175 successes with independent latent inputs and 19,088 with shared inputs. The lowest effort debit broke the tie in favor of no reserve. **The pilot did not establish that repair is unnecessary.**

These shared-regime training contrasts isolate one design choice at a time. They are exploratory.

| Schedule | Banks | Reserve | Joint successes | Missions with defective release | Below 50 |
|---|---|---|---:|---:|---:|
| Binary | 5 AA | None | 18,463 | 381 | 1,165 |
| Binary | 5 AB | None | 18,705 | 112 | 1,184 |
| Binary | 5 AB | Pooled | 18,746 | 112 | 1,143 |
| Three-child | 5 AA | None | 18,829 | 383 | 795 |
| Three-child | 5 AB | None | 19,088 | 112 | 802 |
| Three-child | 5 AB | Pooled | 19,088 | 112 | 802 |

Failure categories overlap. For the three-child AB pool, 303 claims produced 28 depot denials, 17 stock denials and 235 time denials. Of 23 attempts, 20 restored function. A 1,082-hour build leaves only 25.69 hours in its shift. The binary AB pool had 72 claims, 3 depot denials, 5 stock denials and no time denials. It restored 57 of 64 attempts and gained 41 joint successes over its no-reserve counterpart. Neither pooled example had a queued claim in these draws. A deterministic test exercises queueing at the shift limit.

## Fresh check on 100,000 paired missions per regime

Only the locked selection and the predeclared binary five-voter AA comparator without reserve entered this check. A win means only the selected design succeeded. Bounds are simultaneous one-sided 95% lower bounds across both regimes. Gains are percentage points.

| Latent inputs | Selected | Comparator | Wins | Losses | Gain | Lower gain | Lower selected rate |
|---|---:|---:|---:|---:|---:|---:|---:|
| Independent | 95.840% | 92.570% | 3,945 | 675 | 3.270 | 3.059 | 95.686% |
| Shared | 95.473% | 92.625% | 3,524 | 676 | 2.848 | 2.645 | 95.313% |

Under shared inputs, 485 selected missions released a defective, compared with 1,640 for the comparator. With independent inputs, the selected count fell to 82. Both designs lost 2,977 missions to power outages in each regime. Verifier diversity still leaves substantial exposure to shared failures.

In the JSON, joint, short, bad and power count missions. Claims, attempts, restorations, denials, queue encounters and false rejections count events. Spent counts indivisible reserve units. The plan records the full inputs. The training and check objects are keyed by regime and policy. The paired check gives unrounded bounds.

## Replay

From the repository root in a clean Python environment, run

```sh
python3 -m pip install -r research/v6/requirements.txt
python3 -B -m unittest discover
python3 -B -m benchmarks
python3 -B -m simulator.v5.replay --workers 4
python3 -B -m simulator.v6 --check
```

The pilot used CPython 3.12.16 with the pinned NumPy and SciPy versions. Omit `--check` to print a fresh JSON report. The check compares all fields without overwriting the reference. V4 and V5 retain their standard-library workflow. Without the extra dependencies, the V6 mission and optimizer tests are skipped.

## What to test next

Measure the cost of redirecting G3 work and stress the model with persistent reference faults spanning multiple generations. Then compare the same topology with and without diverse references on newly reserved draws. This pilot uses independent environments across generations, a finite menu of dispatch rules and synthetic charges. It leaves arbitrary multistage optimization, independent review, external validation and the V5 confirmatory study open.
