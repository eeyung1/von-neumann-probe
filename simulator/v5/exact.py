"""Probability check for the declared late-failure development law.

This calculation does not call the event engine, the paired runner or the
analytical tree solver. It integrates over potential releases at fixed slots.
It applies only to this timing, supply and independent fault model.
"""
from dataclasses import dataclass
from functools import cache
import json
from math import fsum, prod, sqrt
from pathlib import Path

BASE = Path(__file__).resolve().parents[2] / "research/v5"
LAW = json.loads((BASE / "development.json").read_text())
STUDY = json.loads((BASE / "study.json").read_text())
INPUTS = STUDY["analytical_model"]
PROTECTED = INPUTS["protected_yield"]
G2 = (3, 4, 5, 6)


def _product(a, b):
    # Each coefficient carries only the probability of a defect-free history.
    return tuple(fsum(a[i] * b[k-i] for i in range(max(0, k-len(b)+1),
                                                   min(k+1, len(a))))
                 for k in range(len(a) + len(b) - 1))


@dataclass(frozen=True)
class Terms:
    """Weights conditional on the specified early build pattern.

    Include outage survival and clean releases of all six early positions.
    Each rescue term also includes the probability of functional repair.
    """
    intact: float
    rescue: tuple[float, ...]

    def probability(self, early):
        if len(early) != 6 or not all(0 <= y <= 1 for y in early):
            raise ValueError("need six probabilities")
        clean = prod(early) * self.intact
        restored = fsum(self.rescue[i-2] * (1 - early[i])
                        * prod(early[:i]) * prod(early[i+1:]) for i in range(2, 6))
        return clean + restored


@cache
def terms(policy, defect=LAW["false_release_per_released_slot"],
          outage=LAW["outage_per_generation"], recovery=LAW["recovery_functional_probability"]):
    if not all(0 <= p <= 1 for p in (defect, outage, recovery)):
        raise ValueError("invalid fault or recovery probability")
    if (LAW["failure_hour"] != 1080 or LAW["g2_kit_slots"] != [3, 5]
            or STUDY["objective"]["min_conforming_g6"] != 50
            or STUDY["intervention"]["partial_caps_in_order"][0] != 8):
        raise ValueError("exact check requires the late-failure, cap-eight design")
    n = STUDY["comparison"]["policies"][policy]["protected_slots"]
    terminal = INPUTS["g6_yield_by_protected_slots"][str(n)]
    good = 1 - defect

    @cache
    def branch(slot):
        y = terminal if slot >= 63 else (
            PROTECTED if slot <= n else INPUTS["ordinary_yield"])
        descendants = ((0., 1.) if slot >= 63 else
                       _product(branch(2*slot+1), branch(2*slot+2)))
        result = [y * good * p for p in descendants]
        result[0] += 1 - y
        return tuple(result)

    def weight(repaired=None):
        dist = (1.,)
        for s in G2:
            # Cap eight keeps only the first G3 child under the repaired G2.
            dist = _product(dist, branch(2*s+1))
            if s != repaired:
                dist = _product(dist, branch(2*s+2))
        return ((1 - outage)*good)**6 * fsum(dist[50:])

    # P4 has no feasible restart at hour 1080. Only slots 3 and 5 have
    # local kits. P5 and P6 can draw from the first sibling if necessary.
    allowed = {"P3": (3, 5), "P5": G2, "P6": G2}.get(policy, ())
    return Terms(weight(), tuple(recovery * weight(s) if s in allowed else 0.
                                 for s in G2))


def early_yields(policy):
    n = STUDY["comparison"]["policies"][policy]["protected_slots"]
    return tuple(PROTECTED if i <= n else INPUTS["ordinary_yield"] for i in range(1, 7))


def audit():
    """Compare all published cells to model expectations without fitting inputs."""
    results = json.loads((BASE / "results/paired.json").read_text())
    if results["scenario"] != LAW or not results["complete"]:
        raise ValueError("incompatible development results")
    rows = []
    for cell in results["cells"]:
        p = cell["policy"]
        probability = terms(p).probability(early_yields(p))
        se = sqrt(probability * (1 - probability) / cell["trials"])
        rows.append(dict(policy=p, hardware=cell["hardware"], expected=probability,
                         observed=cell["J"], standardized_error=(cell["J"]-probability)/se))
    return rows


if __name__ == "__main__":
    print(json.dumps(audit(), indent=2))
