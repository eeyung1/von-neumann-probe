"""Separate simultaneous bounds on adaptive gain over one-line eager control."""
import json

from research.v6.phase10.audit.polytope import OUTAGES, score
from simulator.v6.phase7.stress import bounds
from simulator.v6.phase13.study import MODES, RESULTS


def paired(data):
    n = data["plan"]["test_n"]
    # Two endpoints for each of win/loss, scenario, profile, price and service.
    alpha = .05/(4*len(MODES)*len(OUTAGES)*len(data["results"]))
    output = {}
    for key, rows in data["results"].items():
        cases = {}
        for label, row in rows.items():
            adaptive = row["rules"]["adaptive"]
            baseline = row["rules"]["eager"]
            low, neg_high = {}, {}
            for mode, cell in adaptive["counts"].items():
                win, loss = (bounds(cell[k], n, alpha) for k in ("wins", "losses"))
                low[mode] = win["lower"]-loss["upper"]
                neg_high[mode] = loss["lower"]-win["upper"]
            # Bound the difference of the minima by min and max of the differences.
            cases[label] = dict(lower=score(low, OUTAGES[label]),
                                gain=adaptive["mission"]["rate"]-baseline["mission"]["rate"],
                                upper=-score(neg_high, OUTAGES[label]))
        output[key] = cases
    return dict(tail=alpha, comparisons=output)


if __name__ == "__main__":
    print(json.dumps(paired(json.loads(RESULTS.read_text())), indent=2, allow_nan=False))
