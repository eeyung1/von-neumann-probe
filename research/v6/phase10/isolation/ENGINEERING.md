# Isolation mass, checkpoint retry and common faults

**The proposed parts consume the full 50 g. No measured retry or residual fault rate is available.** With both paths at least 97.7% ready in every demand state given controller survival, the [pair calculation](README.md) retains five passes. A new sensitivity test asks how much additional loss the design could tolerate if the assumed availability excludes a common fault.

[Code](engineering.py) · [Results](engineering.json) · [Independent checks](../../../../tests/v6/test_phase10_engineering.py)

## Proposed mass ledger

| Item | One path | Two paths |
|---|---:|---:|
| Local contactor | 12 g | 24 g |
| Optical isolator and driver | 7 g | 14 g |
| Wiring and connectors | 3 g | 6 g |
| Mount and insulation | 3 g | 6 g |
| Total | 25 g | 50 g |

The [base allocation](../resource_audit.py) reaches exactly 100 kg after adding these two paths. Even 0.1 g of growth exceeds the cap unless mass is recovered elsewhere. We need part identifiers, rated voltage, current, interruption and insulation requirements, assembled weights including tolerances, and a mass entry for any new checkpoint hardware. With only a power rating, the required switching current is unknown.

Each 0.65 kg module reserves 300 kWh. If its pack is internal, allocating all module mass to the pack would require 300/0.65 = **461.54 kWh/kg** before allowing any mass for the rest of the module. An external pack needs its own mass entry, supply routing and common-fault analysis. The 50 g controls budget does not resolve this question.

## What would a control-only retry require?

Count a path as ready once, by hour six. A persistent fault may defeat both commands. Without a measured conditional recovery rate the model assigns no reliability gain. Capture the fault time, last valid checkpoint, detection, reset, restoration, lost work, completion, concurrent power and pack energy. Verify that the checkpoint survives the initiating fault and that resuming preserves the required service.

**Illustrative assumptions only.** Suppose detection takes 5 s, optical reset 5 s, restoration 20 s and lost progress 30 s. With all intervals on the critical path, this adds one minute. The original six-hour sequence at 10 kW would finish at 6 h 1 min. Keeping it unchanged would require hiding or eliminating all 60 s of delay.

A separate idealized calculation assumes that the 60 kWh of useful startup work can be compressed into 359 minutes by increasing power. The minimum constant useful power is 60 × 60 / 359 = **10.02786 kW per path**. With two such paths under the model's 25 kW limit, other concurrent loads may draw at most **4.94429 kW**. An assumed 5 kW concurrent load exceeds that ceiling. Charging the full six hours at that power adds only 0.16713 kWh per path against the 40 kWh allowance. The calculation assumes no additional spikes or auxiliary loads. No evidence establishes that acceleration is feasible or that 25 kW is available on the isolated supplies. The archived model still uses 10 kW and six hours.

## How much common loss matters?

Removing a shared bus and ground does not quantify correlation. Identical firmware, shared commands, checkpoint corruption, common protection logic, environmental exposure and manufacturing defects remain possible. For equal conditional marginals t = 0.977 the feasible Pearson correlation of two binary readiness indicators spans **−0.02354 to +1**. Their joint success probability lies between 2t − 1 and t. Subtracting t² and dividing by t(1 − t) yields this range. The design has no measured position within it.

### Extra event that disables both emergency paths

Use this stress **only for a fault excluded from the original start and controller probabilities**. Keep the Phase 10 controller model fixed. Given a live controller and each regular outage state with demand, let c bound the conditional probability of an additional event disabling both emergency paths. This allows the event to concentrate during regular outages and hit otherwise useful starts first. The path floor t applies before this event. If t already includes all causes, use c = 0.

With one regular station remaining, at least one emergency path survives with probability ≥ max(0, t − c). With neither regular station remaining, both survive with probability ≥ max(0, 2t − 1 − c). A single event removes at most c of the useful probability in either case. These limits are sharp, as checked by a separate linear program on the eight combinations of both potential starts and the event. We minimize over the original outage vertices using archived simultaneous conditional bounds. The service outcomes retain the pair model's assumptions about build quality.

| Additional conditional event cap | Expensive-transfer lower bound | Expensive-transfer decision | Scenarios clearing 95% |
|---:|---:|---|---:|
| 0% | 95.089452% | Pass | 5/5 |
| 1% | 95.070695% | Pass | 5/5 |
| 4% | 95.014423% | Pass | 5/5 |
| 5% | 94.995666% | Inconclusive | 4/5 |
| 10% | 94.901881% | Below | 3/5 |

For expensive transfers the lower bound is 0.952041054896 × [0.98 + 0.019702 × max(0, 0.954 − c)]. The 95% threshold occurs at **c = 4.768961%**. At 5% the estimate is 95.041211% and the upper bound is 95.086465%. This new conditional event cap differs from the earlier [5.0516% mixture weight](../dependence/README.md). Neither is an observed rate.

### Separate loss of all clearance

If an additional event disables regular and emergency clearance for the whole mission, the pair lower bound L becomes max(0, L − b) in the worst case for mission event probability b, or L × (1 − b) under independence. The corresponding limits are **0.089452%** and **0.094071%** per mission. These separate stresses start at c = 0. Do not spend both margins at once.

## Verification

Use the [V6 dependencies](../../requirements.txt) from the repository root.

```sh
python3 -B -m research.v6.phase10.isolation.engineering --check
python3 -B -m unittest tests.v6.test_phase10_engineering tests.v6.test_phase10_isolation
```

All calculations reuse archived counts. No new confirmation draws or hardware tests were performed.
