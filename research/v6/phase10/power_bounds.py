"""Conservative planning power without withheld paired counts.

Bonferroni over conditional count shortfalls; no pairing assumptions.
"""
import json
from pathlib import Path
import numpy as np
from scipy.stats import beta, binom
from screen import BACKUP, lower_bound

def main():
    data=json.loads((Path(__file__).resolve().parent.parent/"phase9"/"results.json").read_text())
    n=1000000
    for epsilon in (.001,.0025,.005,.01,.02):
        failure=0.
        scores={}
        for name,p in BACKUP.items():
            bounds={}
            for key,cell in data["scenarios"][name]["conditional"].items():
                prob=cell["rate"]
                k=int(binom.ppf(epsilon,n,prob))
                failure+=binom.cdf(k-1,n,prob)
                bounds[key]=beta.ppf(.00125,k,n-k+1) if k else 0.
            scores[name]=lower_bound(p,bounds,.01,.01,.003)
        print(json.dumps(dict(epsilon=epsilon,scores=scores,joint_power_lower=max(0,1-failure) if min(scores.values())>=.95 else 0.)))
    # Pilot rates are plug-in assumptions, not known population probabilities.
if __name__=="__main__":
    main()
