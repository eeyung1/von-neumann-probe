"""Verify the fixed V6 evidence without running any missions."""
from hashlib import sha256
import json
from math import isclose
from pathlib import Path

from research.v6.phase10.screen import BACKUP, lower_bound
from research.v6.phase10.verify_evidence import N, TAIL, interval, minimum, require

HERE = Path(__file__).resolve().parent
MANIFEST = "2f8bbb1b3c23ba3d83d69e49f86ffb44d90cc2126a7531887b4d9522278e09b6"
ARCHIVE = "777a9c95cdc5687af3809b78f510b2948e04a5d686a92f3cae41851da9cecfc7"


def check(row, p, design, key, cells):
    result = row[key]
    for field in ("rate", "lower", "upper"):
        values = {m: cell[field] for m, cell in cells.items()}
        lp = lower_bound(p, values, *design)
        geometric = minimum(values, p, *design)
        for answer in (lp, geometric):
            require(isclose(answer, result[field], rel_tol=0., abs_tol=1e-10), key+" "+field)
    status = ("pass" if result["lower"] >= .95 else
              "below" if result["upper"] < .95 else "inconclusive")
    require(status == result["status"], key+" decision")


def verify(data):
    raw = (HERE/"lock.json").read_bytes()
    require(sha256(raw).hexdigest() == data["manifest_sha256"] == MANIFEST, "manifest digest")
    lock = json.loads(raw)
    require(len(lock) == 171, "manifest size")
    for name, digest in lock.items():
        require(sha256((HERE.parents[2]/name).read_bytes()).hexdigest() == digest, name)
    require(data["plan"] == json.loads((HERE/"plan.json").read_text()), "protocol mismatch")
    require(data["tail"] == TAIL and data["plan"]["missions_per_scenario"] == N, "tail or count")
    require(set(data["results"]) == set(BACKUP), "scenario coverage")
    traces = set()
    for s, p in BACKUP.items():
        row = data["results"][s]
        counts, partition = row["counts"], row["shocks"]
        require(set(counts) == {"two", "one", "mixed", "island"}, "conditional modes")
        require(set(partition) == {"none", "restored", "failed", "multiple"}, "shock states")
        require(all(type(v) is int and v >= 0 for v in partition.values())
                and sum(partition.values()) == N, "partition mismatch")
        require(max(counts.values()) <= partition["none"]+partition["restored"], "infeasible success")
        require(row["reserved_peak_wh"] <= 66540, "energy overrun")
        trace = bytes.fromhex(row["trace_sha256"])
        require(len(trace) == 32 and trace not in traces, "outcome digest")
        traces.add(trace)
        cells = {m: interval(k) for m, k in counts.items()}
        check(row, p, (.01, .01, .003), "primary", cells)
        check(row, p, (.03, .05, .01), "stress", cells)
        floor = max(0., row["primary"]["lower"]-5*.001*.999**4*.01)
        require(abs(row["concentrated_lower"]-floor) < 1e-12, "restart penalty")
    return data["results"]


def audit():
    raw = (HERE/"results.json").read_bytes()
    require(sha256(raw).hexdigest() == ARCHIVE, "archive digest")
    return verify(json.loads(raw))


if __name__ == "__main__":
    for s, row in audit().items():
        x = row["primary"]
        print(f"{s:10} {x['rate']:.6%} [{x['lower']:.6%}, {x['upper']:.6%}] {x['status']}")
    print("Verified archive, manifest, binomial tails, LP, geometry and decisions. No draws.")
