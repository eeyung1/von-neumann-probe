"""Exploratory Phase 10 screen using frozen Phase 9 conditional bounds."""
from pathlib import Path
import json
from itertools import product
import numpy as np
from scipy.optimize import linprog

TARGET = .95
BACKUP = dict(nominal=0., degraded=.15, severe=.4, common=.4, expensive=.4)

def lower_bound(p, x, d, lam, q=0.):
    # q is additive failure probability per emergency path, not lambda.
    if not (0 <= q <= .98 and 0 <= d <= 1 and 0 <= lam <= 1):
        raise ValueError("invalid probability")
    a, b, h = np.array(list(product((0, 1), repeat=3))).T
    t = .98-q
    up = np.array([x["two"], (1-t)**2*x["one"]+(1-(1-t)**2)*x["mixed"], t*t*x["island"]])
    down = np.array([x["two"], x["one"], 0.])
    cost = (1-lam)*((1-d)*up+d*down)[a+b]+lam*np.where(h,down[a+b],up[a+b])
    fit = linprog(cost, A_ub=[a,a*(p-b)], b_ub=[.02,0.],
                  A_eq=[np.ones(8),b,h], b_eq=[1.,p,d], method="highs")
    if not fit.success:
        raise RuntimeError(fit.message)
    return fit.fun

def main():
    data=json.loads((Path(__file__).resolve().parent.parent/"phase9"/"results.json").read_text())
    for name,p in BACKUP.items():
        x={k:v["lower"] for k,v in data["scenarios"][name]["conditional"].items()}
        base=lower_bound(p,x,.05,0)
        assert abs(base-data["scenarios"][name]["baseline"]["lower"])<1e-9
        print(name, "baseline",base,"zero shutdown",lower_bound(p,x,0,0))
    L=data["scenarios"]["expensive"]["conditional"]["island"]["lower"]
    d=1-(TARGET/L-.98)/(.02*.98**2)
    print("expensive independence shutdown ceiling",d)
    print("exploratory only; no fresh simulation or hardware calibration")

if __name__=="__main__":
    main()
