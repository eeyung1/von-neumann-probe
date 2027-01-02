"""Exploratory sensitivity analysis of completed confirmation counts."""
import argparse
import json
from scipy.optimize import brentq
from screen import BACKUP, lower_bound

def analyze(data):
    assert data["n"] == 2000000 and data["seed"] == 61003
    assert data["candidate"] == [.01,.01,.003]
    output={}
    for name,p in BACKUP.items():
        x={k:v["lower"] for k,v in data["scenarios"][name]["conditional"].items()}
        base=[.01,.01,.003]
        score=lower_bound(p,x,*base)
        margins={}
        for i,(label,maximum) in enumerate(zip(("d","lambda","q"),(1.,1.,.98))):
            def f(value):
                args=base.copy()
                args[i]=value
                return lower_bound(p,x,*args)-.95
            margins[label]=None if f(base[i])<0 else (maximum if f(maximum)>=0 else brentq(f,base[i],maximum))
        output[name]=dict(lower=score,passed=score>=.95,one_at_a_time_ceiling=margins)
    return dict(exploratory=True,scenarios=output)
if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("results")
    args=parser.parse_args()
    with open(args.results) as f:
        print(json.dumps(analyze(json.load(f)),indent=2,allow_nan=False))
