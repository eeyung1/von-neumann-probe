# Phase 10 confirmation proposal

Grok proposed d=0.01, lambda=0.01, q=0.003. Exploratory lower bounds from Phase 9 conditional counts using the regular outage polygon vertices and worst shutdown allocation:
- nominal: 0.9529994885835342
- degraded: 0.9512338492680367
- severe: 0.9613634921522771
- common: 0.9600675969685264
- expensive: 0.950349208759305

The expensive scenario remains binding. The predicted 0.951+ lower bound is not supported by these inputs. This candidate is a hypothetical reliability specification, not a measured hardware improvement.

Proposed confirmation: fix this candidate and retain the Phase 9 mission criteria, five scenarios, four conditional service states, 2% base startup failure, six-hour startup, 16-workshop cap, two 0.65 kg modules, and all resource limits. Use fresh seed 61001 and 1,000,000 potential missions per scenario, with paired conditional draws and 40 exact binomial tails at alpha=0.05/40. Minimize each lower surface using the joint-state LP; require all five lower bounds >=0.95. Check mass ledger and energy/timing separately. Replay the original Phase 9 results and compare LP with vertex method before running confirmation. No optional stopping or candidate replacement using confirmation data. This is a proposal, not a frozen executable protocol; no fresh runs or hardware verification have been performed. Keep PR #2 draft.
