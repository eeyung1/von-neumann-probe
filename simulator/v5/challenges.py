"""Exhaustive development fixtures. Run python3 -B -m simulator.v5.challenges."""
import argparse
from decimal import Decimal as D
from hashlib import sha256
import json
from pathlib import Path

from . import anchors, causes, core
from .mission import Case, Failure, G2, Mission, WINDOW

ROOT = Path(__file__).resolve().parents[2]
STUDY = json.loads((ROOT / "research/v5/study.json").read_text())
OPTIONS = STUDY["challenges"]


def verify_baseline():
    for path, expected in STUDY["baseline"]["sha256"].items():
        if sha256((ROOT / path).read_bytes()).hexdigest() != expected:
            raise ValueError(f"frozen input mismatch: {path}")


def topology():
    """One forced failure per position, plus G2 delays and matched P6 recovery."""
    for slot in range(1, 127):
        for fraction in OPTIONS["failure_window_fractions"]:
            hour = WINDOW * D(str(fraction))
            for delay in OPTIONS["g2_detection_delay_hours"] if slot in G2 else (0,):
                case = Case(name="topology", failures={slot: Failure(hour, delay)})
                for policy in ("P2", "P6") if slot in G2 else ("P2",):
                    row = Mission(policy, "C", case, trace=False).run()
                    expected = 64 - 2 ** (6 - core.generation(slot)) + row["capacity"]
                    if row["K"] != expected or row["B"]:
                        raise ValueError(f"unexpected subtree at {slot}, {hour}, {delay}")
                    yield [policy, slot, int(hour), delay, row["reachable_g6"],
                           row["K"], row["capacity"], row["elapsed_h"]]


def sensitivity():
    a = STUDY["analytical_model"]["anchors"]
    values = []
    for cap in anchors.RECOVERY_CAPS:
        q = anchors.recovery_q_polynomial(cap)
        if abs(q - anchors.recovery_q_live_count(cap)) > 1e-10:
            raise ValueError("recovery recurrences disagree")
        for eta in OPTIONS["isolated_eta"]:
            values.append([cap, eta, anchors.nominal_with_recovery(
                a["v4"], a["eligible"], q, eta)])
    # For equal within-pair yields, sum exact event weights for second children.
    y = anchors.policy_yields("P0")
    mass = 0
    for i in G2:
        weight = 1 - y[i - 1]
        for j in range(1, 7):
            if i != j:
                weight *= y[j - 1]
        if i % 2 == 0:
            mass += weight
    if abs(mass - a["eligible"] / 2) > 1e-12:
        raise ValueError("unexpected sibling availability")
    return {"eligible_and_timely_sibling": mass, "isolated_cap_eta_probability": values}


def restart_limits():
    """Bracket each synthetic uniform-consumption cutoff by 0.001 hour."""
    for hw in "ABC":
        b = core.hardware_budget(hw)
        cutoff = min(D(120), 1080 * b["mass_left_kg"] / b["build_mass_kg"],
                     1080 * b["energy_left_kwh"] / b["build_energy_kwh"])
        for delta in (D("-.001"), D(".001")):
            case = Case(failures={3: Failure(cutoff + delta)}, kit_slots=())
            row = Mission("P4", hw, case, trace=False).run()
            if row["attempted"] != (delta < 0):
                raise ValueError("restart boundary disagrees with ledger")
            yield [hw, cutoff, delta, row["attempted"], row["K"]]


def reserves():
    """Expanded-envelope sensitivity only. Kits are prepositioned, not free.

    Each external cache buys 130 compatible 10 g kits. Stage one per served
    slot before the mission, displacing the same amount of standard material.
    The remainder stays at the depot. No in-mission access to unstaged kits.
    """
    for name, count, staged in (("none", 0, ()), ("one", 1, G2), ("two", 2, G2),
                                ("first_slots_only", 1, (3, 5))):
        for failures in ((), (3,), (4,), (5,), (6,), (3, 5)):
            case = Case(name=name, kit_slots=staged,
                        failures={slot: Failure() for slot in failures})
            m = Mission("P6", "C", case, trace=False)
            result = m.run()
            used = sum(x["kit"] if "kit" in x else 0 for x in
                       (ledger.totals()["consumed_mass"] for ledger in m.ledgers.values()))
            if used > D(".01") or used > count * D("1.30"):
                raise ValueError("unfunded or repeated reserve claim")
            yield dict(store=name, failures=failures, external_kg=count * D("1.30"),
                       staged_kg=result["reserved_kit_kg"], consumed_kg=used,
                       unused_kg=count * D("1.30") - used, K=result["K"],
                       action=result["action"], donor=m.claim.donor_slot if m.claim else None)


def forced():
    pair = (3, 5)
    cases = {
        "two_g2": Case(failures={i: Failure() for i in pair}),
        "known_g1": Case(failures={1: Failure(), 5: Failure()}),
        "depot": Case(unavailable=G2),
        "power": Case(outage=2),
        "batch": Case(defects=pair),
        "reference": Case(missing_reference=pair),
        "shared_bad_reference": Case(defects=pair, bad_reference=pair),
        "verifier": Case(defects=pair, false_accepts=pair),
        "independent_verifier_errors": Case(defects=(3,), false_accepts=(3,),
                                            false_rejects=(5,)),
        "depot_and_power": Case(unavailable=G2, outage=2),
        "failed_repair": Case(failures={4: Failure()}, recovery_verified=False),
        "undetected": Case(failures={3: Failure(delay=None)}),
    }
    for name, case in cases.items():
        r = Mission("P6", "C", case, trace=False).run()
        yield name, {k: r[k] for k in ("K", "B", "J", "missed", "defects", "attempted",
                                      "capacity", "eligible", "detected", "expired")}


def report():
    verify_baseline()
    return dict(synthetic=True, topology_columns=["policy", "slot", "hour", "delay",
                "reachable_g6", "released_good_g6", "restored_cap", "elapsed_h"],
                topology=list(topology()), forced=dict(forced()), recovery=sensitivity(),
                reserve_source="additional prepositioned external stock, sensitivity only",
                reserves=list(reserves()), restart_columns=["hardware", "cutoff_h", "offset_h",
                "accepted", "K"], restarts=list(restart_limits()),
                survival=[dict(c=c, mutually_exclusive=1 - 6*c,
                               **{model: causes.analytic_survival(c, model)
                                  for model in OPTIONS["outage_models"]})
                          for c in OPTIONS["outage_marginals"]])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trace", action="store_true", help="show a sibling recovery trace")
    args = parser.parse_args()
    if args.trace:
        result = Mission("P6", "C", Case(name="transfer", failures={4: Failure()})).run()
    else:
        result = report()
    print(json.dumps(result, default=str, sort_keys=True))


if __name__ == "__main__":
    main()
