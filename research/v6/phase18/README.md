# Phase 18 · What happens when outages cluster?

**Keep V6 in draft.** The reference model again cleared 95% in all five scenarios. The wider stress tests found plausible mathematical counterexamples to a general reliability claim. In degraded conditions, the upper confidence bound fell below 95% when the earlier clearance stress was combined with correlated workshop shocks. None of the new shock or clearance settings represents a measured frequency.

[External physical review brief](PHYSICAL-REVIEW.md) · [Plan](plan.json) · [Conditional counts](counts.json) · [Full grid](results.json) · [Sampler](sample.py) · [Analysis](stress.py) · [Audit](audit.py) · [Tests](../../../tests/v6/test_phase18.py)

## Two sources of evidence

The [frozen Phase 17 study](../phase17/README.md) directly sampled workshop shocks. We held its mission counts and confidence endpoints fixed and varied only the distribution of clearance faults. This reproduces the published primary and stress results without replaying the confirmation.

Separately, we generated two million fresh potential missions per scenario on seed 61801. Each mission has a no-shock outcome and matched one-hour and 20-hour restart outcomes at one assigned boundary. The fresh study reports simultaneous bounds across more conditional quantities. Both studies share the same modeled architecture. Their draws and confidence families are separate.

| Degraded scenario | Workshop model | Clearance model | Estimate | Lower | Upper | Decision |
|---|---|---|---:|---:|---:|---|
| Phase 17 archive | Original | Earlier stress | 95.0536% | 95.0084% | 95.0986% | Pass |
| Phase 17 archive | Original | Combined | 94.8990% | 94.8538% | 94.9439% | Below |
| Fresh | Independent | Primary | 95.1884% | 95.1328% | 95.2436% | Pass |
| Fresh | Independent | Earlier stress | 95.0463% | 94.9907% | 95.1014% | Inconclusive |
| Fresh | Persistent | Primary | 95.0733% | 95.0180% | 95.1282% | Pass |
| Fresh | Persistent | Earlier stress | 94.9314% | 94.8761% | 94.9863% | Below |
| Fresh | Paired | Earlier stress | 94.8144% | 94.7593% | 94.8690% | Below |
| Fresh | Independent | Combined | 94.8917% | 94.8362% | 94.9468% | Below |

A pass requires the simultaneous lower bound to reach 95%. An upper bound below 95% indicates a shortfall under the specified assumptions. The two earlier-stress intervals for independent shocks overlap. The difference in pass decisions is sensitive to sampling and the wider simultaneous correction. It does not invalidate the frozen calculation.

## What breaks the margin?

- **Persistence.** Keep the marginal shock probability at 0.001 for each of five boundaries. Independently timed shocks give about 10 missions per million with two or more hits. With lag-one correlation 0.5, the next shock probability is 0.5005 after a shock and 0.0005 otherwise. More missions exhaust the single restart. The lower bound under primary clearance still passes. Under earlier stress, four scenarios pass and degraded falls below.
- **Paired shocks.** Give each of the ten possible pairs probability 0.00025 and the no-shock path probability 0.9975. Each boundary still has marginal risk 0.001. Every affected mission needs more than one restart. The degraded primary interval is 94.9010%–95.0108%, which is inconclusive.
- **Clearance.** The controller shutdown probability d, overlap weight λ and additional path failure q are (0.01, 0.01, 0.003) for primary, (0.03, 0.05, 0.01) for earlier stress and (0.05, 0.10, 0.02) for combined. Raising any one parameter from earlier stress to its combined setting leaves degraded inconclusive in the archive. Raising all three together puts the upper bound below 95% in both datasets.
- **Recovery alone cannot close the combined clearance gap.** For degraded conditions with no workshop shocks, the four fresh success counts are 1,906,180, 1,889,700, 1,906,180 and 1,906,180. The worst-case upper bound under combined clearance is U = 94.952116%. With five marginal risks of 0.001 the probability of any shock is at most 0.005. Even granting every shocked mission success gives an upper bound of 0.995 U + 0.005 = **94.977355%**. This holds for changes confined to shocked missions with unchanged no-shock behavior, clearance laws and shock independence from potential mission conditions. Prioritize reducing common clearance loss and overlap or improving normal production before spending more energy on restart.

## Reproduction and interpretation

The [plan](plan.json) lists six clearance settings and seven workshop settings. Each workshop row contains the marginal shock probability f, persistence ρ or the paired alternative, conditional recovery probability and fraction of successful restarts taking 20 hours. The remaining successful restarts take one hour. Both use the Phase 15 charge of 500 Wh. The 20-hour sensitivity is a low-power reset, not 20 hours at 0.5 kW. Failed restarts and two or more shocks cannot succeed. The carrier returns at 5 kW over 54.675 h for expensive transfers. Ancestor inspection, slot costs and topology remain fixed.

For the Markov model draw the first shock with probability f, then use ρ × previous shock indicator + (1 − ρ) × f. Enumerate all 32 histories. Weight the no-shock cell and the ten single-shock cells by history and recovery probabilities. Combine the cells within each mode before minimizing over the eight-state clearance distributions. This assumes shock timing and restart type are independent of the latent quality and service outcomes. The paired case is an explicit alternative distribution.

Each 2,500-row block assigns positions cyclically to G1–G5 before observing outcomes. There are 2,000,000 rows without a shock and 400,000 per boundary and duration in each scenario, with shared potential draws. The fresh Clopper–Pearson tails use 0.05/440 for 5 scenarios × 4 modes × 11 strata × 2 endpoints. A union bound and nonnegative mixtures cover the entire fresh grid. The archive retains 0.05/40. There is no pooled or joint 95% claim across the two studies. The independent audit uses beta quantiles, closed-form history probabilities and a linear program. Trace digests use two bytes per mission with successive four-bit masks for no shock, one hour and 20 hours, in two/one/mixed/island order, least significant bit first.

Run from the repository root with Python 3.12 and the [pinned dependencies](../requirements.txt).

```sh
python3 -B -m unittest tests.v6.test_phase18
python3 -B -m research.v6.phase18.audit
OPENBLAS_NUM_THREADS=1 python3 -B -m research.v6.phase18.sample check --workers 6
```

The tests reconstruct the complete grid from the saved counts. The replay verifies fresh counts and outcome order. Neither reruns a frozen confirmation.
