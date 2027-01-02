# V6 pre-merge review · Workshop recovery and carrier returns

**The frozen simulation passed the 95% criterion in all five scenarios.** The minimum simultaneous lower bound was 95.150386% in degraded conditions. Under the prespecified stronger clearance stress, the minimum fell to 95.008355%. The latter margin is only 0.008355 percentage points. Both results depend on assumptions about the workshops, carrier and power system.

[Protocol before sampling](https://github.com/eeyung1/von-neumann-probe/tree/74b70e8852a7e33d0fea0feb9dcf99f6254df9b0/research/v6/phase17) · [Plan](plan.json) · [171-file manifest](lock.json) · [Counts and trace digests](results.json) · [Runner](confirm.py) · [Audit](audit.py) · [PR #2](https://github.com/eeyung1/von-neumann-probe/pull/2)

## Decision and evidence

The success event requires at least 50 conforming sixth-generation probes by hour 14,400 and no defective releases at any generation. The rule requires every scenario's simultaneous lower bound to reach 95%. The last column varies only the clearance model.

| Scenario | Joint estimate | Lower bound | Upper bound | Stronger stress lower bound |
|---|---:|---:|---:|---:|
| Nominal | 95.373559% | 95.328481% | 95.418344% | 95.327476% |
| Degraded | 95.195703% | 95.150386% | 95.240730% | 95.008355% |
| Severe | 96.193471% | 96.153036% | 96.233607% | 96.005527% |
| Common | 96.077584% | 96.036546% | 96.118324% | 95.889256% |
| Expensive transfers | 95.594961% | 95.551519% | 95.638110% | 95.407871% |

We ran the precommitted design on seed 61701 with 2,000,000 potential missions per scenario in 2,500-row blocks. Scenarios and terminal service modes share draws. There are 10 million scenario evaluations. The rows cannot be pooled as independent missions. The same workshop shock histories occur in each scenario.

| Shock history | Missions per scenario |
|---|---:|
| None | 1,990,181 |
| One, successful restart | 9,707 |
| One, failed restart | 92 |
| Two or more | 20 |

### A calculation to check independently

For degraded conditions, successes over two million trials were 1,906,212 with two regular stations, 1,889,855 with one, 1,906,212 with mixed service and 1,906,212 with two emergency stations. Compute the one-sided Clopper–Pearson lower endpoint of each count at 0.05/40. Minimize their weighted sum over the [eight-state outage model](../phase10/audit/polytope.py) with backup outage 0.15 and (d, λ, q) = (0.01, 0.01, 0.003). The result should be 0.9515038569. The counts already include workshop shocks. Applying an extra survival multiplier would count them twice.

The 40 tails cover both endpoints, four service modes and five scenarios. A union bound allows arbitrary dependence among these paired estimates. The minimization is monotone in each conditional probability. The audit uses binomial tail inversion, an eight-state linear program and a separate geometric calculation. It checks all 30 primary and stress estimates and endpoints against the simulation report. These checks establish numerical consistency. External scientific review remains open.

## Which recovery policy went forward?

- [Phase 14](../phase14/README.md) directly tested 99.5% startup success and no additional generation delay. With permanent shared workshop loss, only two scenarios passed.
- [Phase 15](../phase15/README.md) allowed one paid restart anywhere between G1 and G6. Returning the expensive carrier at 5 kW for 54.675 hours enabled moves at G3 and G6. The largest gain came from G3. This design went forward unchanged.
- [Phase 16](../phase16/README.md) separately tested a 4 kWh, 92% early line restoration. It rescued nine of 250,000 expensive-transfer missions in the two-station comparison. The conditional gain was about 0.0036 percentage points. We excluded this additional intervention.
- Phase 17 sampled the timing and outcome of workshop shocks directly. It preserved Phase 15's 99.5% activation, 99% line retention, 0.1% shock probability at each transition and one 99% restart within one hour. A failed restart or a second shock ends production. Generation power failures and inspection defects remain separate.

The founder reservation reaches 100 kg with 50 g total for isolation. Maximum modeled activation and restart use was 66.50 of 66.54 kWh, leaving 40 Wh. A moved build occupies 99.455 kg and 19,989.335 kWh of its own slot including clearance. The 500 Wh reset is control energy. It cannot replace a workshop or power a full emergency startup.

## Stress limits and open questions

1. **Clearance faults.** Raising (d, λ, q) to (0.03, 0.05, 0.01) leaves the degraded lower bound near the decision boundary. The wider ranges in [the dependence study](../phase10/dependence/README.md) remain relevant.
2. **Concentrated restart failures.** The probability of exactly one shock and a failed restart is 5 × 0.001 × 0.999⁴ × 0.01. Subtracting this entire probability from the primary lower bounds gives a minimum of 95.145406%. This deliberately conservative allowance permits those failures to move to otherwise successful missions. It holds fixed the marginal failure probability, shock process and potential mission outcomes. It does not cover additional failures or arbitrary shock timing dependence.
3. **Combined sensitivity.** Applying the same subtraction to the stronger stress after the run gives 95.003375%. This exploratory calculation leaves about 34 missions per million of margin. It is not another confirmation.
4. **Physical limits.** The proposal assumes production equipment already exists at the site, a working one-hour reset, isolated clearance paths, and a lower-energy full return with no new hardware. Source mass, concurrent loads, spare fabrication, extraction and repair-time distributions need measurements. [Power accounting](../phase10/isolation/SHARED.md) and [workshop reproduction](../phase10/workshops/README.md) explain why this is a conditional simulation of a fleet. It does not establish autonomous physical replication.

## Reproduce and review

Use the repository root, Python 3.12, NumPy 2.3.5 and SciPy 1.17.0. The first four commands after installation verify the frozen files, run both archive audits and run the regression suite. The final command replays the full Phase 17 stream without overwriting the archive.

```sh
python3 -m pip install -r research/v6/requirements.txt
python3 -B -m research.v6.phase17.confirm verify
python3 -B -m research.v6.phase17.audit
python3 -B research/v6/phase10/verify_evidence.py
python3 -B -m unittest discover
OPENBLAS_NUM_THREADS=1 python3 -B -m research.v6.phase17.confirm check --workers 6
```

The outcome digests cover each mission's five shock bits, successful single restart and four terminal success indicators in order. They support replay checks without retaining every raw latent input. Phase 10 remains a separate archived experiment with aggregate counts only. Its original draw order cannot be authenticated from that archive.

Before merging the simulation work, independently check the degraded calculation, the restart concentration allowance and the carrier and founder ledgers. Report any discrepancy with the commit, case and reproduction steps. Keep physical validation distinct from the decision to merge the computational evidence.
