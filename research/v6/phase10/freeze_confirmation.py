"""Generate a lock before any confirmation draws; never overwrite a lock."""
import json
from hashlib import sha256
from pathlib import Path
import subprocess
from confirm import ROOT, HERE, N, SEED, CANDIDATE

def main():
    target=HERE/"confirmation-lock.json"
    if target.exists():
        raise FileExistsError(target)
    paths=subprocess.check_output(["git","ls-files","-z"],cwd=ROOT).decode().split("\0")
    files={}
    for name in sorted(filter(None,paths)):
        p=ROOT/name
        if name.startswith(("simulator/","benchmarks/","research/v6/","tests/")):
            files[name]=sha256(p.read_bytes()).hexdigest()
        if name.startswith("research/v6/") and name.endswith("plan.json"):
            def check(x):
                if isinstance(x,dict):
                    for k,v in x.items():
                        if k.endswith("seed") and v==SEED:
                            raise ValueError("seed reused: "+name)
                        check(v)
                elif isinstance(x,list):
                    for v in x: check(v)
            check(json.loads(p.read_text()))
    lock=dict(n=N,seed=SEED,candidate=list(CANDIDATE),files=files,
              source_commit=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT).decode().strip())
    with target.open("x") as f:
        json.dump(lock,f,indent=2,sort_keys=True)
        f.write("\n")
if __name__=="__main__":
    main()
