"""Post-pilot simultaneous lower bounds on the eager policy's paired advantage."""
import json

from research.v6.phase10.audit.polytope import OUTAGES, score
from simulator.v6.phase7.stress import bounds
from simulator.v6.phase12.study import MODES, PROFILES, RESULTS, RULES


def advantage(cells, p, n, alpha):
    # Positive means that eager won a mission the alternative lost.
    differences = {}
    for mode, cell in cells.items():
        lost = bounds(cell["losses"], n, alpha)["lower"]
        won = bounds(cell["wins"], n, alpha)["upper"]
        differences[mode] = lost-won
    return score(differences, p)


def paired(data):
    # One family across both contrasts, including all modes and scenarios.
    tail = .05/(2*len(PROFILES)*len(OUTAGES)*len(MODES)*(len(RULES)-1))
    n = data["plan"]["test_n"]
    return {policy: {name: {label: advantage(row["rules"][policy]["conditional"],
                                            OUTAGES[label], n, tail)
                            for label, row in scenarios.items()}
                     for name, scenarios in data["profiles"].items()}
            for policy in RULES if policy != "eager"}


if __name__ == "__main__":
    print(json.dumps(paired(json.loads(RESULTS.read_text())), indent=2, allow_nan=False))
