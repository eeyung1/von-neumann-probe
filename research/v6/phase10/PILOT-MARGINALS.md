# Pilot marginal counts

Source: ../phase9/results.json, 1M draws per scenario. State order two, one, mixed, island.

| Scenario | Two | One | Mixed | Island |
|---|---:|---:|---:|---:|
| nominal | 953641 | 945912 | 953641 | 953641 |
| degraded | 953025 | 944943 | 953025 | 953025 |
| severe | 963119 | 954830 | 963119 | 963119 |
| common | 961831 | 953547 | 961831 | 961831 |
| expensive | 952134 | 952134 | 952134 | 952134 |

These are existing Phase 9 marginals, not Grok's withheld pilot vectors. They suffice for power_bounds.py under plug-in marginal assumptions, without assuming cross-scenario coupling. Equal marginal counts do not establish identical paired outcomes. No numerical power bound has yet been executed. Confirmation seed 61003 remains reserved.
