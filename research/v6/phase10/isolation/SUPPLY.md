# Can a central source replace the emergency packs?

**The 300 kWh per module is an energy reservation.** The [original accounting](../../../../simulator/v6/phase8/emergency.py) does not size a physical pack. The 461.54 kWh/kg figure applies only if a 0.65 kg module carries all 300 kWh internally. The proposed alternative of a steady 1.389 kW source plus two 40 kWh buffers cannot start both modules by hour six, even with ideal delivery. Its buffers also exceed the founder mass cap.

[Calculation](supply.py) · [Results](supply.json) · [Tests](../../../../tests/v6/test_phase10_supply.py) · [Prior common-fault analysis](ENGINEERING.md)

## Use the correct energy interval

The [20,000 kWh allowance](../../../../simulator/v6/design.py) applies per slot. The 14,400 h deadline spans the whole mission. Dividing these gives 1.388889 kW but says nothing about instantaneous source capacity. The [founder build](../../../../simulator/v6/capacity.py) alone uses 18,893.46 kWh over 1,085.5 h, averaging 17.4053 kW during that build. A separate central store or a generator with higher peak output needs explicit accounting. We do not assume that founder fabrication and terminal emergency starts occur together.

## Test the proposed supply with ideal delivery

Grant the pair all 1.388889 kW continuously, two full 40 kWh buffers, no conversion losses, no rate limit on buffer discharge and no other loads. The archived service queue permits 16 back-to-back clearances per module when all 32 workshops are ready. The full-service case is a capacity check. The six-hour startup requirement applies even with fewer arrivals.

| Elapsed time | Cumulative pair demand | Source plus initial buffers | Shortfall |
|---|---:|---:|---:|
| 6 h, two 10 kW starts | 120 kWh | 88.333 kWh | **31.667 kWh** |
| 46 h, plus 40 h at 5 kW per path | 520 kWh | 143.889 kWh | **376.111 kWh** |

Power demand falls after startup. A constant source with total usable buffer B must deliver at least max(0, (120 − B)/6, (520 − B)/46) kW to cover both intervals. For B = 80 kWh this is **9.565217 kW**. Without storage it is **20 kW**. An average over the mission could coexist with a higher peak if the extra equipment delivering it is specified. The 40 kWh difference between reservation and service is unused energy allowance. Treating it as charged storage requires additional assumptions.

## Mass check

At the proposed 0.5 kWh/kg, 40 kWh requires **80 kg per path** in cells. The founder already reserves 98.65 kg before the two 0.65 kg modules and isolation. The earlier isolation budget was **50 g total**. Increasing it to 50 g per path already reaches 100.05 kg before adding any new storage.

| Isolation | Optimistic founder mass if cells replace both modules entirely | If cells are additional |
|---|---:|---:|
| 50 g total | 258.70 kg | 260.00 kg |
| 50 g per path | 258.75 kg | 260.05 kg |

The optimistic column grants zero mass to the displaced module functions. Both columns omit generator, packaging and delivery hardware beyond existing allocations. The cell assumption comes from the proposal and has no measured support in this study.

## What happens if two starts are impossible?

Keep the archived outage and service model, remove two-module service during double regular outages, and grant perfect individual emergency starts with a live controller when one regular station remains. This deliberately optimistic calculation ignores mass infeasibility and any further losses from the new supply. It bounds the worst-case modeled performance under the six-hour rule. It cannot predict a redesigned schedule with late starts.

| Scenario | Lower | Upper | Decision |
|---|---:|---:|---|
| Nominal | 95.345873% | 95.435576% | Pass |
| Degraded | 93.373626% | 93.462134% | Below |
| Severe | 94.360148% | 94.439019% | Below |
| Common failures | 94.239497% | 94.319620% | Below |
| Expensive transfers | 93.300023% | 93.389201% | Below |

Only **one of five** clears the target. Even the upper bounds fall below 95% for the other four. These are sensitivity calculations from existing simultaneous bounds. The original confirmation remains unchanged.

## A direct-delivery alternative to investigate

Assume the existing 25 kW supply can serve both paths and charge all conversion losses to the two 300 kWh reservations. The necessary delivery efficiency is at least max(20/25, 260/300) = **86.67%** with no other loads. At an illustrative 90%, the source supplies 22.222 kW during startup, leaving only 2.778 kW for concurrent loads. Each path uses 288.889 kWh at full service. At 85% the power fits but the energy reservation fails.

These checks establish necessary resource limits only. No generator, converters or distribution system have been qualified. A shared source, protection device, command path or distribution fault can defeat both isolated branches. Measure loaded voltage, current, peak demand, derating, efficiency, mass and availability during each regular outage state. Identify whether a lost source affects only emergency paths or all clearance. Do not double count faults already in the measured path rates or controller model.

With adequate delivery and 97.7% conditional path readiness including all causes, the [pair lower bound](README.md) is 95.089452%. A separate stress with **4.77% additional conditional common loss** gives an expensive-transfer lower bound of **94.99998052%**, narrowly inconclusive. The exact crossing is about 4.76896139%. Rounding it up changes the decision. This event cap cannot be inferred from electrical isolation alone.

## Reproduce

From the repository root using the [V6 dependencies](../../requirements.txt), run

```sh
python3 -B -m research.v6.phase10.isolation.supply --check
python3 -B -m unittest tests.v6.test_phase10_supply
```

The tests compare the queue schedule to 32 simultaneous arrivals and integrate energy in half-hour intervals. Neither command draws new confirmation missions.
