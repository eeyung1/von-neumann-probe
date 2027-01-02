# Independent planning power

Executed SciPy binom.ppf, beta.ppf and eight-state HiGHS LP on repository Phase 9 marginal counts. Candidate d=.01, lambda=.01, q=.003. At epsilon=.005 per conditional count, results (n, minimum LCB at quantile, union lower power):

- 1000000: .9497953579833514, 0 (inconclusive bound)
- 1500000: .9500175074854396, .9005871793745125
- 2000000: .9501489386391606, .9006573568067212
- 3000000: .9503054888933057, .9004371327532789

Recommend 2M potential missions per scenario for confirmation planning, retaining alpha=.00125 per tail. This gives a conservative >=90% power bound conditional on plug-in pilot probabilities, without dependence assumptions. Not a guarantee under pilot uncertainty. Expensive availability factor .998806130358 must multiply the conditional bound; Grok's LP=CP assertion is incorrect. No fresh simulation or repository regression replay executed. Seed 61003 unused. Protocol not frozen. External reviewer deferred until final pre-merge review per user direction. Main unchanged.
