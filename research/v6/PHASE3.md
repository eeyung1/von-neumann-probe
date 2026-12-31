# V6 phase 3 · Inherited defects and shared transport

**A shared carrier made the timing rule matter.** When every transfer had to fit one shift, the flexible schedule lost its advantage over binary at about 1.40 times the reference transfer cost. Allowing downstream workshops to absorb delays kept the two-bank design ahead through the modeled mass limit of 3.6923×.

**The verifier result depends on independence.** Under strong persistence, adding an independently sourced third verifier bank reduced missions with repeated defective releases from 237 to 6 per 200,000. This is a synthetic comparison. Whether a third reference can actually avoid the shared faults of the first two remains open.

[Protocol](PHASE3_PROTOCOL.md) · [Stage inputs](phase3-plan.json) · [All scores, counts and intervals](phase3.json) · [Phase 2](PHASE2.md)

## 1. Inherited defects

Track each child back to the workshop that actually made it, including a replacement workshop after routing. Each released defective parent can transmit a defect to each child. Rejected parents have no offspring. A mission succeeds only if it releases at least 50 conforming G6 probes and no defective in any generation. A repeat means that at least two generations released defectives.

The table follows the two-bank AB design with one carrier and downstream slack at ρ = 0.9 and 1× transfer cost. Each row uses the same 200,000 mission draws.

| Transmission per child | Inherited defective builds | Inherited releases | Missions with any defective | Missions with repeats |
|---|---:|---:|---:|---:|
| 0% | 0 | 0 | 962 | 60 |
| 50% | 721 | 419 | 962 | 237 |
| 100% | 2,151 | 1,273 | 962 | 296 |

All three rows had 193,740 joint successes. Inheritance starts after the first defective release has already disqualified the mission. A success-only metric therefore misses the additional exposure. Repeats also occur without inheritance because reference faults can persist.

## 2. Contention and cascading delays

At 50% transmission and strong persistence, the following designs use the same G3 demand and two verifier banks. Parallel is the Phase 2 timing control. Strict serializes transfers and refuses a job if it would overrun the current shift. Carry serializes transfers and admits a job if six subsequent shifts can absorb the delay by hour 14,400.

| Cost | Dispatch | Transfers | Time denials | Joint success |
|---|---|---:|---:|---:|
| 1× | Parallel | 15,971 | 1,958 | 96.6730% |
| 1× | Strict | 10,461 | 7,596 | 96.0410% |
| 1× | Carry | 17,913 | 0 | 96.8700% |
| 1.5× | Parallel | 3,240 | 14,851 | 94.6660% |
| 1.5× | Strict | 2,946 | 15,155 | 94.6465% |
| 1.5× | Carry | 17,913 | 0 | 96.8700% |

At 1.5×, 6,734 requests waited behind another transfer under carry. Of 18,113 requests, 200 lacked a spare workshop. Late arrivals delayed 15,684 workshop starts at G4, 1,952 at G5 and 360 at G6. The delay counts are workshops across all missions. No admitted build exceeded the final deadline. This assumes independently powered workshops, immediate carrier availability after handoff and no additional downstream congestion.

## 3. Where does binary regain the lead?

Compare three-child AB with binary AB on 300,000 new paired draws at ρ = 0.9. Routing costs three setup effort units. Scale multiplies transfer mass, energy and duration. At 1× the transfer uses 0.65 kg and 300 kWh and takes 15–27 hours.

| Timing rule | Empirical tie starts just above | Binary leads just above | Last grid point favoring routing with interval above zero | First grid point favoring binary with interval below zero |
|---|---:|---:|---:|---:|
| Parallel | 1.412978× | 1.413203× | 1.36× | 1.47× |
| Strict shared carrier | 1.400194× | 1.400319× | 1.34× | 1.46× |

Across 1×–1.5× each single-shift eligibility cutoff equals 25.6923 hours divided by the slot's unscaled delivery time. Two deliveries cannot fit a single carrier's shift. The sweep reevaluates affected missions at each eligibility change, including replacement by later requests. The six decimal places locate changes in this finite sample. The grid reports simultaneous paired intervals, without assuming a unique population crossing.

**Carry has a different limit.** A build uses 97.6 kg of a 100 kg slot. The remaining 2.4 kg permits a transfer scale of 2.4/0.65 = 3.6923077. To bound performance throughout the feasible range, count all 1,986 missions whose complete transfer queue might exceed available slack as failures. Every other mission retains the same assignments up to the mass cap. Even this conservative comparison favored carry by 1.283 points, with a simultaneous lower bound of 1.126 points. Above the cap no transfer fits, while setup effort remains spent. Binary then led by 0.874 points. This limit applies to AB and the declared resource model.

## 4. Optimizing success and repeat exposure

Evaluate all 12 combinations of four schedules and three verifier arrangements on 30,000 training missions per scenario. The six scenarios combine persistence of 0, 0.9 or 1 with transfer costs of 1× or 1.5×. The weighted objective adds ten loss units for a repeat to the one already incurred for mission failure, then minimizes the worst scenario average. The penalty is a research choice.

Both this objective and minimizing failure alone selected **carry ABC**. It was the only nondominated training choice on the two worst-case counts. The penalty caused no change in selection. The selected policy achieved 95.7280%, 97.1465% and 98.1380% joint success on the 200,000-mission check at the three respective persistence levels, at both prices. Power failures cluster under high persistence as in Phase 2.

Because the two objectives agreed, a separate follow-up used a new seed to compare carry ABC with carry AB. ABC adds a third five-voter bank with a reference independent of A and B, while charging mass, energy, time and displaced prevention effort. A and B retain their original shared fault model. Both prices gave identical counts within each row. Each row represents 200,000 paired missions, without pooling prices.

| Persistence | AB success | ABC success | AB repeats | ABC repeats |
|---|---:|---:|---:|---:|
| 0 | 95.3680% | 95.6890% | 7 | 0 |
| 0.9 | 96.7320% | 97.0295% | 237 | 6 |
| 1 | 97.8305% | 98.0900% | 424 | 23 |

At ρ = 0.9, the joint success gain was 0.2975 percentage points [0.221, 0.374]. Repeat probability fell by 0.1155 points [0.090, 0.141]. At ρ = 0, the repeat interval includes zero. Each family uses simultaneous 95% bounds as described in the protocol. These cover simulation sampling error only.

## Replay

Install the [V6 dependencies](requirements.txt). From the repository root run

```sh
python3 -B -m unittest discover
python3 -B -m benchmarks
python3 -B -m simulator.v5.replay --workers 6
python3 -B -m simulator.v6 --check
python3 -B -m simulator.v6.phase2 --check
python3 -B -m simulator.v6.phase3 --check
```

Omit the final `--check` to print the report. The reference stores all training scores, original checks, mechanism controls, event sweeps and supplementary bank comparisons. The next evidence needed is the dependence of C on the first two references and measured distributions for transfer time, return travel and delay recovery.
