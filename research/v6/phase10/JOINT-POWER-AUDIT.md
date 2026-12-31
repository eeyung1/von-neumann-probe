# Joint power audit

Grok confirms the normal approximation n=866575 and reports single-binomial power 94.57% at n=1M, p=.951005, alpha=.00125. The latter is not independently verified here.

Positive pairing alone does not establish joint power near minimum marginal power. Bonferroni controls coverage, not power. For scenario pass events E_i, max(0,1-sum_i P(E_i^c)) <= P(intersection E_i) <= min_i P(E_i). The actual marginal pass probabilities must refer to the weighted conditional lower-bound procedure, not a single binomial proxy.

Proposed next gate: replay Phase 9 and extract paired four-state success bitmask frequencies for each scenario. Estimate joint power by multinomial resampling of these 16-cell distributions at n=1M, recomputing exact conditional bounds and worst-case LP for each replicate. Use an independent planning seed, report Monte Carlo uncertainty and sensitivity to pilot probabilities. Keep confirmation seed 61001 unused until protocol and code are frozen. Retain candidate d=.01, lambda=.01, q=.003 provisionally. No joint power result or fresh confirmation is claimed. Main unchanged.
