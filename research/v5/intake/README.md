# Calibration intake

The two CSV files contain headers only. Work on private copies outside this repository. Use anonymous IDs. Keep evaluation outcomes in a separate location. This tool expects only assignment metadata for the evaluation split.

1. Register the eligible opportunity list and choose a site or independent production batch split before fitting. Assign shared dependencies to the same block. Record the assignment digest in the study log before accessing calibration results.
2. Record every calibration opportunity once, including refusals, failures, missing observations and late completions. Keep evaluation records out of this file.
3. Run from the repository root.

```sh
python3 -B -m simulator.v5.intake /private/assignment.csv /private/calibration.csv --split-by batch
```

The command reads the two supplied files locally and prints a JSON summary. It rejects unknown or held-out opportunity IDs, duplicate IDs, missing rows, groups crossing splits and inconsistent releases. It cannot prevent an operator from handing it the wrong file. Use access control for the real holdout.

## Assignment

| Fields | Meaning |
|---|---|
| opportunity | One unique scheduled opportunity, including any recovery |
| site, batch, block | Site, globally unique batch ID and common-cause block ID. Keep related attempts together. |
| split | calibration or evaluation |
| hardware, policy, slot | A to C, P0 to P6, ordinal 1 to 126 |
| process, source | Process revision and reference to the source record or manifest |

No unknown assignment fields are permitted. Blocks and batches always stay together. A site split also keeps all batches at a site together. Store the mapping and provenance separately.

## Calibration

Keep header order. Use ? for unknown numerical fields and unavailable source IDs. Use zero only for a known zero. The two status fields and truth have their own explicit missing values.

| Fields | Meaning |
|---|---|
| opportunity | ID in the registered calibration subset |
| first | released, refused, failed, late or missing. Released means released on time, regardless of conformance. |
| first_hours, final_hours | Hours since slot opening at first disposition and at the end of follow-up |
| first_kg, first_kwh, first_peak_kw | First attempt material, energy and peak load |
| cause, failure_hour, delay_hours | Trigger, occurrence since opening and detection delay |
| recovery, restored_cap | none, declined, failed, released, late or unknown. Use 2, 4, 8 or 16 for a known restored capacity and 0 or ? otherwise. |
| extra_kg, extra_kwh, extra_peak_kw | Additional recovery and delivery cost and peak load, excluding first-attempt charges |
| truth, truth_source | good, bad or unknown for the final candidate and the blinded reference record |
| reference, verifier | IDs for the operational reference and verification process |
| reserve_source, reserve_effort | Funding source and calibrated effort debit, if available. Record the allocation method separately. Never substitute a synthetic threshold for a measurement. |

The first-release range counts missing outcomes first as all failures and then as all successes. It measures missing-data sensitivity, not sampling uncertainty. A recovered child cannot improve the first-attempt numerator. Observed overruns stay in the summary. Unknown costs, concurrent loads and shared dependencies require separate reconciliation. The validator cannot verify that a manifest is complete, prove independence or authorize a confirmatory claim. It never writes into the simulator or updates frozen inputs.
