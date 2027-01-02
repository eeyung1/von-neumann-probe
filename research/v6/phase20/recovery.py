"""Secondary stress. Allow reset failure and duration to depend on potential outcomes."""
from math import fsum
import json

from research.v6.phase10.audit.polytope import OUTAGES, score
from research.v6.phase18.stress import weights
from .audit import COUNTS, MODES, STRESS, intervals, require
from .study import DIR

REPORT = DIR/"recovery.csv"


def intersection(p, lower):
    """P(assigned this duration AND would succeed at it), given one shock."""
    return max(0., p+lower-1.)


def stress(data):
    for s, responses in data["counts"].items():
        for r, rows in responses.items():
            cells = intervals(rows)
            for c, design in STRESS["clearance"].items():
                floors = {k: score({m: values[m][1] for m in MODES}, OUTAGES[s], tuple(design))
                          for k, values in cells.items()}
                for w, (f, rho, recovery, slow) in STRESS["workshop"].items():
                    # Force all singletons into the 1h bin to extract their
                    # unconditional weights before assigning recovery outcomes.
                    law = weights(f, rho, 1., 0.)
                    total = [law["none"]*floors["none"]]
                    for i in range(1, 6):
                        fast = intersection(recovery*(1-slow), floors[f"1h_G{i}"])
                        late = intersection(recovery*slow, floors[f"20h_G{i}"])
                        total.append(law[f"1h_G{i}"]*(fast+late))
                    yield (s, r, w, c), fsum(total)


def table(data):
    yield "scenario,fraction,workshop,clearance,conservative_lower"
    for key, lower in stress(data):
        yield ",".join(key)+f",{lower:.10f}"


def verify(data, primary):
    rows = dict(stress(data))
    require(rows.keys() == primary.keys(), "secondary coverage")
    for key, lower in rows.items():
        require(0 <= lower <= primary[key]["lower"]+1e-12, "secondary bound")
    require(REPORT.read_text() == "\n".join(table(data))+"\n", "secondary report")
    return rows


if __name__ == "__main__":
    print("\n".join(table(json.loads(COUNTS.read_text()))))
