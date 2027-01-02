"""Planning only. Never consume confirmation seed 61001."""
import json
from pathlib import Path
import argparse
import numpy as np
from scipy.stats import beta
from screen import BACKUP, lower_bound

HERE = Path(__file__).resolve().parent
STATES = ("two", "one", "mixed", "island")
ALPHA = .05/40
CANDIDATE = (.01,.01,.003)

def regression():
    data = json.loads((HERE.parent/"phase9"/"results.json").read_text())
    for name,p in BACKUP.items():
        row = data["scenarios"][name]
        for field in ("rate","lower","upper"):
            x = {k:v[field] for k,v in row["conditional"].items()}
            for point in row["dependence"]:
                np.testing.assert_allclose(lower_bound(p,x,.05,point["weight"]),point[field],rtol=0,atol=1e-9)
    candidate = json.loads((HERE/"exploratory-results.json").read_text())["candidate"]
    for name,p in BACKUP.items():
        x = {k:v["lower"] for k,v in data["scenarios"][name]["conditional"].items()}
        np.testing.assert_allclose(lower_bound(p,x,.01,.01,.005),candidate["bounds"][name],rtol=0,atol=1e-9)
    print("Regression checks passed")

def power(path, reps=10000, n=1000000):
    # Input: scenario -> 16 integer counts; bit i corresponds to STATES[i].
    # Cross-scenario independence is NOT assumed: report union-bound joint power.
    counts = json.loads(Path(path).read_text())
    pilot = json.loads((HERE.parent/"phase9"/"results.json").read_text())
    rng = np.random.default_rng(61002)
    bits = ((np.arange(16)[:,None] >> np.arange(4)) & 1)
    passes = {}
    for name,p in BACKUP.items():
        c = np.asarray(counts[name])
        if c.shape != (16,) or not np.issubdtype(c.dtype,np.integer) or np.any(c<0) or c.sum()!=1000000:
            raise ValueError("invalid pilot counts")
        expected = [pilot["scenarios"][name]["conditional"][k]["successes"] for k in STATES]
        np.testing.assert_array_equal(c@bits,expected)
        k = rng.multinomial(n,c/c.sum(),size=reps)@bits
        bounds = beta.ppf(ALPHA,np.maximum(k,1),n-k+1)
        bounds[k==0]=0
        hits = sum(lower_bound(p,dict(zip(STATES,b)),*CANDIDATE)>=.95 for b in bounds)
        rate = hits/reps
        lo = float(beta.ppf(.01,hits,reps-hits+1)) if hits else 0.
        passes[name] = dict(rate=rate,se=float(np.sqrt(rate*(1-rate)/reps)),lower=lo)
    print(json.dumps(dict(marginal=passes,joint_union_lower=max(0,1-sum(1-v["lower"] for v in passes.values())),joint_upper_point=min(v["rate"] for v in passes.values()),reps=reps,seed=61002),indent=2))

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--counts")
    parser.add_argument("--reps",type=int,default=10000)
    args=parser.parse_args()
    regression()
    if args.counts:
        power(args.counts,args.reps)
