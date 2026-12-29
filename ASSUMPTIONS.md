# What remains to be measured

This register separates modeling decisions from measurements. The [reference results](benchmarks/reference.json) quantify consequences of the inputs. All physical parameters below remain hypotheses.

| Assumption | Consequence if wrong | Evidence needed |
|---|---|---|
| Two children per parent, six generations, immutable slot identity | The terminal distribution and deadline change | Justify the topology and mission utility of 50 survivors |
| First four builds yield 99.95%, the other 122 yield 99.5% | The predicted population can be optimistic | Count every eligible start, refusal, failed inspection and late completion, stratified by generation and site |
| Independent 0.5% catastrophic outage per generation | Shared depot or power failures can affect multiple generations | Record outages, domain of impact, duration, recovery and conditional build outcomes |
| Residual defect allocations survive a move from five masters to two sets of five | The 95.0079% calculation may cease to apply | Recount all release-authorizing decisions, characterize shared causes and justify the ceiling conditional on surviving outages |
| A 3% binary component error and a mixture of independent and copied five-bit vectors | Real corruption may have different clustering, severity and error values | Estimate joint rates from labeled events including silent incorrect agreements. Compare additional dependence models |
| Independent reference and independent final verification | A bad candidate could pass both checks | Test unavailable, stale and internally inconsistent references, plus verifier failure and shared power faults |
| 0.28 kg for ten archives and interfaces, 1 kg extra structure, 1.70 kg redundancy | A design can exceed the 100 kg reservation | Weigh complete assemblies including shielding, thermal, wiring, power, spare and interface hardware once each |
| Each extra kg removed costs 188 kWh | The ordering of viable designs can change | Measure build and trimming energy at A, B and C over repeat builds. The slope was extrapolated from a different operation |
| Independent 10 g parts kits remain accessible from a shared depot | Descendants can be stranded even with good data | Account for depot construction, transport, delivery windows, spare inventory, competing requests and failures |
| Slower rebuild at constant energy, no concurrent load and 3 h final verification | Five cycles may be infeasible | Measure peak power, stage times, waiting, repeated damage and complete requalification against the original acceptance criteria |

## How to challenge the model

1. Freeze the candidate design, stopping rule and reference data before collecting outcomes. Separate calibration and evaluation sets. Preserve a record of rejected and missing trials.
2. Test the split recovery path on representative independent disagreements. Record one outcome per build after all allowed attempts. Measure total time, energy, spare use and independent verification. Retain fixed stress strata as separate diagnostics.
3. Test the intact-looking but wrong agreement path independently. Include checks where the depot is unreachable. Keep a ground-truth reference outside both sets. Account for false acceptance and unnecessary quarantine separately.
4. Validate the operational mixture before weighting stress results. Where failure rates are unknown, publish a sensitivity range. Never infer an unconditional event rate from a sample selected solely for disagreements.
5. Reassess the mission calculation with justified release floors and defect ceilings. Check the margin against uncertainty in all inputs and report which assumptions determine the decision.

## Scope

The model omits propulsion, cruise, autonomous resource acquisition, workshop creation, detailed material compatibility, long-term radiation qualification and the complete supply chain. The code has no operational control path. Recovery, quarantine and verification are simulated labels. The full fleet has no demonstrated manufacturing closure.
