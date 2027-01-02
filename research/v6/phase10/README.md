# Phase 10 · Confirmation of the isolated clearance model

**All five scenarios passed the prespecified 95% lower-bound criterion at the frozen settings.** Expensive transfers were the limiting case at **95.090444%**, 0.090444 percentage points above target. These are synthetic mission probabilities. Component reliability, physical isolation and the mass allocated to it remain unverified.

[Original counts and bounds](evidence/confirmation-results.json) · [Original manifest](evidence/confirmation-lock.json) · [Protocol](CONFIRMATION-PROTOCOL.md) · [Verification code](verify_evidence.py) · [Draft PR #2](https://github.com/eeyung1/von-neumann-probe/pull/2)

## Workshop capacity and seed mass

[Stochastic capacity and extinction](workshops/STOCHASTIC.md) · [Cooperative growth and commissioning delays](workshops/GROWTH.md) · [Capacity bounds and feedstock accounting](workshops/README.md) · [Generation tables](workshops/results.json)

Fifty terminal probes require at least 101 successful builds. One serial line can complete at most 13 in the mission window. Both full schedules use 32 productive parents at G6. The reliability results assume parallel fabrication capacity. Autonomous creation and powering of that capacity remain open.

## Isolation and retry requirements

[Shared-source outage limits and modular power](isolation/SHARED.md) · [Central supply and storage audit](isolation/SUPPLY.md) · [Supply results](isolation/supply.json)

The 300 kWh allocation per module is an energy budget. A proposed 1.389 kW source plus two charged 40 kWh buffers falls 31.67 kWh short of simultaneous startup. Under the six-hour rule, losing two-module service leaves only one passing scenario even with optimistic single-module service. A higher peak supply needs its own mass, load and shared-failure checks.

[Conditional availability, proposed hardware tests and timing](isolation/README.md) · [Results](isolation/results.json)

With at least 97.7% availability per emergency path in each live-controller demand state, arbitrary dependence between starts retains five passes. The minimum lower bound is **95.089452%**. The 50 g allocation still needs physical verification. A second full startup would exceed both the six-hour window and the dedicated pack at maximum service. No retry credit is included.

## Follow-up on shared failures

[Dependence tests, derivation and replay instructions](dependence/README.md) · [Sensitivity results](dependence/results.json)

Allowing the two emergency starts to depend on each other while keeping their individual availability fixed in each outage state preserved five passes. Allowing startup failures to concentrate during regular outages reduced the worst-case pass count to one, even with unchanged overall start frequencies. The frozen result applies to its specified dependence model. This follow-up uses archived counts and a separate replay of the Phase 9 pilot.

## Mathematical review

[Derivation, coverage proof and joint power checks](audit/README.md) · [Paired pilot counts](audit/pilot-histogram.json) · [Resampling data](audit/paired-results.json)

Direct enumeration of the eight-state distributions reproduced all 15 reported mission estimates and endpoints. The 40-tail coverage guarantee allows arbitrary pairing within a mission row. A separate power analysis uses the earlier Phase 9 pilot population. The original Phase 10 archive contains aggregate counts only, so it cannot establish the historical draw order.

## What ran

The protocol's final sentence describes the commit **before** the experiment. The planning notes in this directory record earlier proposals. The following runs establish which design was tested.

1. [Freeze run 53002450478](https://github.com/eeyung1/von-neumann-probe/actions/runs/53002450478) produced the manifest for [source 7387058](https://github.com/eeyung1/von-neumann-probe/tree/738705871f8e4d61dab9751cca7a87e4c1eadd90). It identifies 142 frozen files.
2. [Confirmation run 53002530676](https://github.com/eeyung1/von-neumann-probe/actions/runs/53002530676) used the [workflow at e0e0646](https://github.com/eeyung1/von-neumann-probe/blob/e0e0646cb895b6f990d507ce1a47847ee824d3a9/.github/workflows/phase10-confirmation.yml). It checked out the earlier source, downloaded its lock and ran [confirm.py](confirm.py) with seed **61003**, now consumed. It used 2,000,000 potential missions per scenario in 2,500-mission blocks. The same draws were reused across the four service states and across scenarios. Do not pool the rows.
3. This archive preserves both JSON files byte for byte. The two runs supplied identical copies of the manifest. The archive is under `evidence/` to keep it separate from the runner's working input. No new confirmation draws were used to create this report.

| Scenario | Mission estimate | Simultaneous lower | Simultaneous upper | Decision |
|---|---:|---:|---:|---|
| Nominal | 95.390862% | 95.345865% | 95.435568% | Pass |
| Degraded | 95.210755% | 95.165506% | 95.255712% | Pass |
| Severe | 96.211233% | 96.170892% | 96.251277% | Pass |
| Common failures | 96.088905% | 96.047926% | 96.129587% | Pass |
| Expensive transfers | 95.136034% | 95.090444% | 95.181334% | Pass |

Success requires at least 50 conforming sixth-generation probes by hour 14,400 and no defective release in any generation. The mission estimate combines conditional counts with a worst-case outage distribution. There is no single observed mission-success count to divide by two million for these estimates.

## How to verify without rerunning the experiment

Use Python 3.12 from the repository root with a clean checkout and original line endings.

```sh
python3 -m pip install -r research/v6/requirements.txt
python3 -B research/v6/phase10/verify_evidence.py
python3 -B research/v6/phase10/post_confirmation.py research/v6/phase10/evidence/confirmation-results.json
python3 -B -m unittest tests.v6.test_phase10_evidence
```

The first Python script checks the archived file digests and all 142 source digests. It inverts binomial tails and independently minimizes the outage model by checking polygon vertices and the points where shutdown allocation changes. The second script uses the original [linear program](screen.py) to calculate one-at-a-time ceilings. Neither regenerates the simulation draws. The archive contains aggregate counts, without individual trial histories.

| GitHub Actions ZIP | Artifact ID | SHA-256 before extraction |
|---|---:|---|
| confirmation-lock | 18345233037 | `8a7646b685a84c451df86838e596f8819d66d491a2c890822c2ce73bf1994211` |
| phase10-confirmation-results | 18345796383 | `4c7201036becb69ba7cf3bb8e45f3170e24d935a4a7cdfa06c5fec61521cd3ad` |

## From station counts to mission probability

The four service states are two regular stations, one regular, one regular plus one emergency, and two emergency stations. With no regular service, a lone module can clear at most 16 workshops and yield at most 32 probes. That outcome cannot reach 50.

The model uses a common emergency shutdown probability **d = 1%**, a **λ = 1%** mixture of worst-case dependence with independent shutdowns, and an **additive** per-path failure increment **q = 0.003**. Per-module availability conditional on avoiding common shutdown is 0.98 − 0.003 = 0.977. The mixture weight is distinct from an outage probability or correlation coefficient. These inputs specify a hypothetical design with residual dependence.

For each of the 20 conditional probabilities, the Clopper–Pearson lower and upper endpoints each use a tail probability of 0.05/40. The union bound provides at least 95% simultaneous coverage under the sampling model, even with shared draws. Nonnegative service weights preserve the bounds. Each estimate and endpoint is minimized separately over regular outage and shutdown overlap.

For expensive transfers all four service states had 1,904,995 successes in 2,000,000 draws. Their conditional lower bound is 0.952041054896. At the worst regular double outage of 2%, the mission bound is

```text
0.952041054896 × [0.98 + 0.977² × (0.99 × 0.02 × 0.99 + 0.01 × 0.01)]
= 0.950904441983
```

## Exploratory sensitivity after confirmation

These calculations reuse the original conditional bounds. They do not change the frozen decision. Varying each input alone understates the risk of several changes together.

| Common shutdown d | Dependence weight λ | Added failure q | Minimum lower bound | Passing |
|---:|---:|---:|---:|---:|
| 1% | 1% | 0.3% | 95.090444% | 5/5 |
| 3% | 1% | 0.3% | 95.045370% | 5/5 |
| 1% | 5% | 0.3% | 95.054821% | 5/5 |
| 1% | 1% | 1% | 95.064880% | 5/5 |
| 3% | 5% | 1% | 94.950937% | 4/5 |
| 5% | 0% | 0% | 95.037270% | 5/5 |

At the combined stress point the expensive-transfer interval crosses 95%, so the finding is inconclusive. The last row uses Phase 9's independent-shutdown settings on the fresh counts. It also passes. The confirmation alone cannot establish that the isolation proposal caused an improvement.

## Limits before engineering use

The [resource audit](resource_audit.py) adds 0.05 kg to 99.95 kg, leaving no founder mass margin. Reserved energy is 19,933.46 kWh, leaving 66.54 kWh. Two modules starting together require 20 kW in the model. Each module reserves 300 kWh and can draw 260 kWh. If a module must store its entire 300 kWh allocation inside its 0.65 kg, even assigning all module mass to energy storage implies about 462 kWh/kg. The design needs an explicit storage and mass ledger.

The study does not demonstrate that contactors, optical controls, wiring and insulation fit inside 50 g. It does not measure d, λ or q. Physical review needs a parts list, loaded timing and power measurements, and fault tests covering loss of shared upstream supplies. The [Phase 9 blackout test](../phase9/README.md) remains relevant. An independent upstream blackout of about 0.0951% per mission would exhaust the confirmed margin if every such blackout prevents success.
