"""Exploratory mapping; uses frozen Phase 9 bounds, not fresh trials."""
import json
from pathlib import Path
from screen import BACKUP, lower_bound, TARGET

def main():
    data = json.loads((Path(__file__).resolve().parent.parent / "phase9" / "results.json").read_text())
    bounds = {n: {k:v["lower"] for k,v in data["scenarios"][n]["conditional"].items()} for n in BACKUP}
    def evaluate(d, lam, q):
        return {n: lower_bound(p,bounds[n],d,lam,q) for n,p in BACKUP.items()}
    origin = evaluate(0,0,0)
    assert min(origin.values()) >= TARGET
    print("origin",origin)
    for d in (0,.005,.01,.02,.03,.04,.05):
        for lam in (0,.005,.01,.02,.05,.1,.5,1):
            scores = evaluate(d,lam,0)
            if min(scores.values()) < TARGET:
                print(d,lam,None,min(scores,key=scores.get))
                continue
            lo,hi=0.,.98
            for _ in range(40):
                mid=(lo+hi)/2
                if min(evaluate(d,lam,mid).values()) >= TARGET:
                    lo=mid
                else:
                    hi=mid
            scores=evaluate(d,lam,lo)
            print(d,lam,lo,min(scores,key=scores.get))
    print("candidate",evaluate(.01,.01,.005))

if __name__ == "__main__":
    main()
