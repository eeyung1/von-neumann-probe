"""Proposed confirmation runner. Requires a committed protocol lock."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0,str(ROOT))
from simulator.v6.phase9.study import block, freeze, LOCK, PLAN9
from simulator.v6.phase7.stress import bounds
from screen import BACKUP, lower_bound

N = 2000000
SEED = 61003
CANDIDATE = (.01,.01,.003)

def run(workers):
    lock = json.loads((HERE/"confirmation-lock.json").read_text())
    if lock["n"] != N or lock["seed"] != SEED or lock["candidate"] != list(CANDIDATE):
        raise ValueError("confirmation plan mismatch")
    for path,digest in lock["files"].items():
        if sha256((ROOT/path).read_bytes()).hexdigest()!=digest:
            raise ValueError("changed frozen input: "+path)
    if freeze()!=json.loads(LOCK.read_text()):
        raise ValueError("Phase 9 lock mismatch")
    rows = {name:Counter() for name in BACKUP}
    step = PLAN9["block"]
    jobs = ((SEED,name,i,min(step,N-start)) for name in rows
            for i,start in enumerate(range(0,N,step)))
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for name,counts in pool.map(block,jobs):
            rows[name].update(counts)
    results={}
    for name,p in BACKUP.items():
        cells={k:dict(successes=v,**bounds(v,N,.05/40)) for k,v in rows[name].items()}
        scores={f:lower_bound(p,{k:v[f] for k,v in cells.items()},*CANDIDATE)
                for f in ("rate","lower","upper")}
        results[name]=dict(conditional=cells,mission=scores,passed=scores["lower"]>=.95)
    return dict(n=N,seed=SEED,candidate=CANDIDATE,scenarios=results,
                passed=all(v["passed"] for v in results.values()))

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--workers",type=int,default=4)
    args=parser.parse_args()
    print(json.dumps(run(args.workers),indent=2,allow_nan=False))
