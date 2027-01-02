# Phase 6 protocol · Forecasting terminal capacity and reserving standby service

[Parameters](phase6-plan.json) · [Phase 5 model](PAPER.md)

## Scope and freeze

This test concerns the synthetic hardware C model only. Keep Phase 5's dynamic inspections, late routing, 2.5-hour clearance, full returns, six generations and 126 reservations. Use fresh streams for policy selection and confirmation. Commit this protocol, executable model, selection results and a lock on the selected policy before running the confirmation seed. No validation samples enter policy selection. No V5 evaluation data are used. Independent draws test sampling error within the assumed model. Independent physical inputs and external review remain outstanding.

## Provisioning

The primary station is always present when the generation has power. Compare zero, one or two hot backups. A design with hot capacity can also carry one cold standby. At most two stations can serve simultaneously. A second hot unit protects against the first hot unit failing. All backups are exposed to common loss. If no hot unit is available, automatically attempt to start the cold unit. It becomes available six hours after the generation opens if startup succeeds. Failed attempts also consume startup energy. The primary continues during startup. Queue jobs in order of observed readiness, then parent index. Never change verification or release a late build to clear a queue.

Reserve each module's full mass and energy in the first founder slot. A hot module requires 0.95 kg and 440 kWh. Cold standby requires 0.65 kg and 300 kWh, including a 60 kWh allowance for each of three possible starts. Power for startup comes from the reserved energy at 10 kW. Clearance itself remains individually charged at 5 kW to each workshop's first build. Reject designs above 100 kg or 20,000 kWh, even if a module would rarely run. Treat the modules as prepositioned equipment. These assumed costs do not establish manufacturing or deployment feasibility. Each hot module also consumes 0.6 prevention effort units and cold standby consumes 0.4, displacing prevention on the first nine builds.

## Observation model

Let p be the Phase 5 backup outage probability and f the declared common fraction. A common shock with probability fp disables every auxiliary module for that generation. Otherwise each hot unit independently fails with probability (p−fp)/(1−fp). Cold standby fails with probability 0.10 conditional on no shock. The first hot unit uses the same uniform as the paired Phase 5 comparator. The common shock is the lowest fp portion of that uniform. Generation power is a separate mandatory prerequisite.

Before G1 generate 40 independent synthetic readiness tests under the same law, separate from actual mission availability. Record the fraction with insufficient terminal clearance capacity. For two shifts of duration W and full build time H, the primary can clear at most floor(2(W−H)/2.5) workshops in time for their second job. A second station contributes the same count after subtracting its startup delay from the available time. Cap potential G6 output at 61 and allow 32 first jobs. This is an optimistic capacity bound. Estimate the chance of falling below 50 with the posterior mean (failures+1)/42 under a uniform prior. The controller sees this history, the first two inspection decisions and the quoted transfer cost. It cannot see future station states.

If both founder jobs pass, choose binary continuation when the forecast risk reaches the selected cutoff, when even all installed hot capacity cannot reach 50, or when the round trip is unaffordable. Otherwise try the third founding child. A cutoff of one disables the risk trigger. The precommitted baseline is Phase 5's full dynamic policy with one hot backup, no forecast and no standby.

## Selection and independent synthetic check

1. Use 30,000 paired missions in each of five named scenarios. Search all feasible module counts and cutoffs, using only one cutoff for a primary alone. Minimize the greatest scenario loss count, defined as failures plus ten times repeats. Break ties by smaller total loss, then lower reserved mass, lower energy and policy name. Publish every score and rejected layout. Lock one policy for all environments.
2. Run 1,000,000 fresh paired missions per scenario with no early stopping. Use the plan seed and block number for NumPy PCG64, matching potential draws across policies and scenarios. Stream 5 supplies auxiliary failures, stream 6 supplies prior inspections. Keep the earlier simulator's streams unchanged. Never pool scenarios.
3. For each scenario, lower-bound success and paired wins and upper-bound paired losses at tail probability 0.05/(3×5) using one-sided Clopper–Pearson limits. Check the bounds with a separate beta-quantile implementation. Require a simultaneous lower bound of at least 95% for success in **every** scenario. Separately require a strictly positive lower bound on paired gain everywhere to recommend replacement. Improvements in some scenarios cannot compensate for failure elsewhere. Report power-independent capacity forecasts, actual shortages, fallback attempts and successful starts, repeated releases, defective releases, terminal shortfall and overlap. All other comparisons are descriptive.

## Mechanism diagnostics added before confirmation

The minimax selection does not install a backup. On a separate 100,000 paired draws per scenario, report the following descriptive controls to evaluate the two mechanisms directly. For one hot backup, cross forecast cutoffs of 5% and 100% with standby absent or present. Keep the hardware and forecast costs in each case. Neither these controls nor their outcomes can change the locked policy or the family of 15 primary limits. The full selection and all configuration and code hashes are recorded in the lock. For phase 6 the baseline retains Phase 5's assumptions and fits within the new one-hot resource envelope.
