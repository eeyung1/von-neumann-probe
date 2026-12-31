# V6 phase 2 · Fault persistence and the price of flexible routing

**Flexible routing helped when a transfer usually fit the remaining 25.69 hours.** With strong persistence and a three-unit setup charge, the three-child design beat binary by 1.760 percentage points at the reference transfer cost. Raising the transfer cost by 50% reversed that result. Repeated defective releases also became more frequent as faults persisted, even when overall success improved.

[Protocol](PHASE2_PROTOCOL.md) · [Input grid](phase2-plan.json) · [All counts and paired intervals](phase2.json) · [Pilot](README.md)

These are synthetic sensitivity tests. Each of five environments uses the same 200,000 new mission draws for 20 designs. The pilot choice stays fixed. Success requires at least 50 conforming G6 probes and no defective releases in any generation. All matched topology comparisons use two five-voter banks with different references (AB) and no recovery reserve. The pilot's binary comparator used a shared reference (AA), so its rates answer a different question.

## When failures repeat

The table follows the original three-child AB policy. The repeat probability is the fraction of transitions after both references were permissive in which both stayed permissive. It measures the potential environment even after extinction. The last three columns count missions out of 200,000. A repeated release means a defective escaped inspection in at least two generations.

| Environment | Joint success | Both references repeat | Any power cut | Any defective release | Repeated release |
|---|---:|---:|---:|---:|---:|
| Fresh each generation | 95.4485% | 1.54% | 5,828 | 1,005 | 2 |
| All drivers, ρ = 0.5 | 95.6265% | 14.17% | 5,462 | 1,036 | 11 |
| All drivers, ρ = 0.9 | 96.7900% | 54.75% | 3,171 | 971 | 48 |
| All drivers, ρ = 1 | 97.8580% | 100.00% | 1,022 | 933 | 114 |
| Reference memory, ρ = 0.9 | 95.5185% | 54.75% | 5,798 | 923 | 43 |

The model keeps each generation's marginal fault rates constant. At ρ = 0.9, 5,970 potential power cuts fell on 3,171 missions. With fresh conditions, 5,898 cuts affected 5,828 missions. The first cut ends a mission, so concentrating later cuts in already lost missions raises average success. The paired gain was 1.3415 points [1.105, 1.578]. It would be misleading to infer that persistent failures are safer.

With persistence concentrated in the references, the gain was only 0.070 points [−0.115, 0.255]. The repeated-release count still rose to 43. AB outperformed AA on joint success in all five environments. Under strong persistence, AB had 48 repeat missions against 192 for AA. These counts are descriptive. They do not estimate real-world verifier independence.

## How much can routing cost?

The three-child schedule has six possible G2 workshops for eight G3 positions. The fixed schedule loses a position when its assigned workshop is unavailable. The flexible schedule can move it to another workshop's spare second shift. The setup charge reduces G1 and G2 prevention effort even if no transfers occur.

At the reference price, a transfer needs 0.65 kg and 300 kWh. It takes 15 hours at 20 kW plus a uniform 0–12 hours for handoff. The scale multiplies mass, energy and time together. A build needs 1,082 hours in a 1,107.69-hour shift. At 2×, even the fastest transfer needs 30 hours. Time was the binding limit throughout this grid. Every modeled transfer fit the mass and energy ceilings individually.

**Strong persistence, three setup units**. Binary achieved 94.8435% and fixed three-child achieved 94.0970%. Each priced policy faced 18,355 requests across 200,000 missions. Gains are percentage points.

| Transfer scale | Admitted | Time denials | Joint success | Gain vs fixed | Gain vs binary |
|---|---:|---:|---:|---:|---:|
| 1× | 16,150 | 1,994 | 96.6035% | +2.5065 | +1.7600 |
| 1.5× | 3,249 | 15,052 | 94.5295% | +0.4325 | −0.3140 |
| 2× | 0 | 18,335 | 93.9010% | −0.1960 | −0.9425 |

The remaining requests had no spare shift. The 1× transfers consumed 10,497.5 kg, 4,845,000 kWh and 328,062 workshop hours in aggregate. The interval for the gain over binary was [1.548, 1.971] points at 1× and [−0.507, −0.121] at 1.5×. At the higher price, flexible routing still improved on fixed three-child but lost to binary.

**Effect of setup cost under strong persistence**. Each entry is the gain over fixed three-child in percentage points.

| Setup effort | Free transfer | 1× | 1.5× | 2× |
|---:|---:|---:|---:|---:|
| 0 | +2.6930 | +2.5260 | +0.5895 | 0.0000 |
| 3 | +2.6855 | +2.5065 | +0.4325 | −0.1960 |
| 6 | +2.6730 | +2.4730 | +0.2150 | −0.4690 |
| 9 | +2.6605 | +2.4385 | −0.0590 | −0.8195 |

With nine setup units and 1.5× transfer cost the interval spans zero [−0.1915, 0.0735]. Across all five environments, 1× beat binary at every tested setup charge. At 1.5× with three or more setup units, binary won in every environment. The grid brackets a change in ranking. The actual price and exact crossover remain unknown.

## Reproduce and interpret

Use the [pilot environment](README.md#replay) and run from the repository root.

```sh
python3 -B -m simulator.v6.phase2 --check
```

Omitting `--check` prints the full report without changing the reference. Each environment contains potential hazards, outcomes by design and paired contrasts as fractions. The 169 intervals have simultaneous coverage of at least 95% under the assumed simulation law. They cover Monte Carlo uncertainty only.

This experiment assumes a specific assignment order, equal spare workshops, parallel transfers and no persistent damage inherited by children. Only latent environmental drivers persist. The scale links time and physical costs, so the study cannot independently estimate their real prices. Measure handoff times and shared transport contention before choosing a topology. Track repeated defective releases alongside the mission success metric.
