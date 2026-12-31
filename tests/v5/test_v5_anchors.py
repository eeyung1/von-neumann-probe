import json
import unittest
from math import exp, fsum, prod
from pathlib import Path

from simulator.v5 import anchors

STUDY_PATH = Path(__file__).resolve().parents[2] / "research" / "v5" / "study.json"
STUDY = json.loads(STUDY_PATH.read_text(encoding="utf-8"))
TOL = 1e-10


class AnalyticalAnchorTests(unittest.TestCase):
    def assertAnchor(self, actual, expected, msg=None):
        self.assertAlmostEqual(actual, expected, delta=TOL, msg=msg)

    def test_g6_and_slot_yields_match_study(self):
        model = STUDY["analytical_model"]
        expected_g6 = model["g6_yield_by_protected_slots"]
        for protected_text, expected in expected_g6.items():
            protected = int(protected_text)
            self.assertAnchor(anchors.g6_yield(protected), expected)
            yields = anchors.slot_yields(protected)
            self.assertEqual(len(yields), anchors.SLOTS)
            self.assertEqual(yields[:protected], (anchors.PROTECTED_YIELD,) * protected)
            self.assertEqual(
                yields[protected:62], (anchors.ORDINARY_YIELD,) * (62 - protected)
            )
            self.assertEqual(yields[62:], (expected,) * 64)
        self.assertEqual(anchors.g6_yield(4), anchors.ORDINARY_YIELD)

        policies = {"P0": 4, "P1": 6, "P2": 7}
        for policy, protected in policies.items():
            self.assertEqual(
                anchors.policy_yields(policy), anchors.slot_yields(protected)
            )

    def test_nominal_probabilities_by_two_methods(self):
        study = STUDY["analytical_model"]["anchors"]
        expected = {
            "P0": study["v4"],
            "P1": study["protect_six"],
            "P2": study["protect_seven"],
        }
        for policy, target in expected.items():
            yields = anchors.policy_yields(policy)
            slot = anchors.slot_nominal_probability(yields)
            live = anchors.live_count_nominal_probability(yields)
            self.assertAnchor(slot, target, f"{policy} slot polynomial")
            self.assertAnchor(live, target, f"{policy} live-count recurrence")
            self.assertAnchor(slot, live, f"{policy} methods")

            slot_dist = anchors.slot_distribution(yields)
            live_dist = anchors.live_count_distribution(yields)
            self.assertEqual(len(slot_dist), anchors.TERMINALS + 1)
            self.assertEqual(len(live_dist), anchors.TERMINALS + 1)
            self.assertAnchor(fsum(slot_dist), 1.0)
            self.assertAnchor(fsum(live_dist), 1.0)
            self.assertEqual(len(slot_dist), len(live_dist))
            for k, (a, b) in enumerate(zip(slot_dist, live_dist)):
                self.assertAnchor(a, b, f"{policy} count {k}")

    def test_effort_profile_matches_blueprint(self):
        table = {
            "P0": (183.8834, 181.4664),
            "P1": (183.8834, 181.9073),
            "P2": (183.8834, 182.0244),
        }
        reserved = []
        for policy, (expected_reserved, expected_expected) in table.items():
            yields = anchors.policy_yields(policy)
            report = anchors.effort_report(yields)
            self.assertEqual(report["reserved_effort"], anchors.reserved_effort(yields))
            self.assertEqual(
                report["expected_consumed_effort"],
                anchors.expected_consumed_effort(yields),
            )
            self.assertEqual(report["expected_attempts"], anchors.expected_attempts(yields))
            self.assertEqual(report["expected_builds"], anchors.expected_builds(yields))
            self.assertAlmostEqual(report["reserved_effort"], expected_reserved, delta=5e-5)
            self.assertAlmostEqual(
                report["expected_consumed_effort"], expected_expected, delta=5e-5
            )
            reserved.append(report["reserved_effort"])
        self.assertAnchor(max(reserved), min(reserved))

        for y in (
            anchors.PROTECTED_YIELD,
            anchors.ORDINARY_YIELD,
            anchors.g6_yield(6),
            anchors.g6_yield(7),
        ):
            x = anchors.slot_effort(y)
            self.assertAnchor(1.0 - (1.0 - anchors.BASELINE_YIELD) * exp(-anchors.BETA * x), y)

    def test_eligibility_probability(self):
        study = STUDY["analytical_model"]["anchors"]
        h = anchors.PROTECTED_YIELD
        p = anchors.ORDINARY_YIELD
        expected = study["eligible"]
        self.assertAnchor(anchors.eligibility_probability(), expected)

        # Direct event enumeration on the P0 G1/G2 slots: both G1 succeed,
        # exactly one of the four G2 builds fails.
        g1 = h * h
        g2 = (h, h, p, p)
        event = 0.0
        for failed in range(len(g2)):
            probability = g1
            for index, y in enumerate(g2):
                probability *= (1.0 - y) if index == failed else y
            event += probability
        self.assertAnchor(event, expected)

        factorized = h ** 4 * p ** 2 * (2 * (1 - h) / h + 2 * (1 - p) / p)
        self.assertAnchor(factorized, expected)

        self.assertEqual(anchors.eligibility_probability(1.0, 1.0), 0.0)
        self.assertEqual(anchors.eligibility_probability(0.0, 0.0), 0.0)
        self.assertAnchor(anchors.eligibility_probability(1.0, p), 2 * p * (1 - p))

    def test_recovery_q_anchors_by_two_methods(self):
        recovery = STUDY["analytical_model"]["anchors"]["recovery"]
        self.assertEqual(tuple(item["cap"] for item in recovery), anchors.RECOVERY_CAPS)
        for item in recovery:
            cap = item["cap"]
            q_poly = anchors.recovery_q_polynomial(cap)
            q_live = anchors.recovery_q_live_count(cap)
            self.assertAnchor(q_poly, item["q"], f"cap {cap} polynomials")
            self.assertAnchor(q_live, item["q"], f"cap {cap} live count")
            self.assertAnchor(q_poly, q_live, f"cap {cap} methods")

            poly = anchors.recovery_distribution_polynomial(cap)
            live = anchors.recovery_distribution_live_count(cap)
            self.assertEqual(len(poly), 49 + cap)
            self.assertEqual(len(live), 49 + cap)
            self.assertAnchor(fsum(poly), 1.0)
            self.assertAnchor(fsum(live), 1.0)
            for k, (a, b) in enumerate(zip(poly, live)):
                self.assertAnchor(a, b, f"cap {cap} terminal count {k}")
            self.assertAnchor(fsum(poly[anchors.TARGET:]), q_poly)
            self.assertAnchor(1.0 - fsum(poly[:anchors.TARGET]), q_poly)

    def test_cap_requires_single_slot_chain(self):
        p = anchors.ORDINARY_YIELD
        for cap in anchors.RECOVERY_CAPS:
            d = cap.bit_length() - 1
            single_slots = 4 - d
            # Literal tree shape: 4-d single permitted slots, then d binary levels.
            literal = anchors.normal_level_polynomials(p, levels=d)[d]
            for _ in range(single_slots):
                literal = [p * x for x in literal]
                literal[0] += 1.0 - p

            branch = anchors.restored_branch_polynomial(cap)
            live = anchors.restored_branch_live_count(cap)
            self.assertEqual(len(branch), cap + 1)
            self.assertEqual(len(live), cap + 1)
            for a, b, c in zip(branch, literal, live):
                self.assertAnchor(a, b, f"cap {cap} literal chain")
                self.assertAnchor(a, c, f"cap {cap} live branch")

            binary_slots = sum(2 ** level for level in range(1, d + 1))
            required = single_slots + binary_slots
            self.assertEqual(required, 2 ** (d + 1) + 2 - d)
            self.assertAnchor(branch[cap], p ** required)
            self.assertAnchor(anchors.restored_branch_polynomial(cap, 1.0)[cap], 1.0)
            self.assertAnchor(anchors.restored_branch_polynomial(cap, 0.0)[0], 1.0)

    def test_eta_boundaries_and_derived_anchors(self):
        study = STUDY["analytical_model"]["anchors"]
        a0 = anchors.slot_nominal_probability(anchors.policy_yields("P0"))
        a2 = anchors.slot_nominal_probability(anchors.policy_yields("P2"))
        pe = anchors.eligibility_probability()
        self.assertAnchor(a0, study["v4"])
        self.assertAnchor(a2, study["protect_seven"])

        for item in study["recovery"]:
            cap = item["cap"]
            q = anchors.recovery_q_live_count(cap)

            eta_star = anchors.break_even_eta(a0, a2, pe, q)
            self.assertAnchor(eta_star, item["break_even"], f"cap {cap} break-even")
            self.assertAnchor(
                anchors.nominal_with_recovery(a0, pe, q, eta_star),
                a2,
                f"cap {cap} break-even ties P2",
            )

            r0 = anchors.nominal_with_recovery(a0, pe, q, 0.0)
            self.assertEqual(r0, a0)
            self.assertAnchor(r0, study["v4"], f"cap {cap} eta=0")

            r1 = anchors.nominal_with_recovery(a0, pe, q, 1.0)
            self.assertAnchor(r1, item["max_nominal"], f"cap {cap} eta=1")
            self.assertAnchor(r1, a0 + pe * q, f"cap {cap} maximum")

            r95 = anchors.nominal_with_recovery(a0, pe, q, 0.95)
            self.assertAnchor(r95, item["nominal_at_eta_095"], f"cap {cap} eta=0.95")

            half = anchors.nominal_with_recovery(a0, pe, q, 0.5)
            self.assertAnchor(half, 0.5 * (r0 + r1))

    def test_input_checks(self):
        for protected in (-1, 63, True, 4.0):
            with self.assertRaises(ValueError):
                anchors.slot_yields(protected)
            with self.assertRaises(ValueError):
                anchors.g6_yield(protected)
        with self.assertRaises(ValueError):
            anchors.policy_yields("P9")
        for bad in ([0.5] * 125, [-0.1] * 126, [1.1] * 126, [float("nan")] * 126):
            with self.assertRaises(ValueError):
                anchors.slot_distribution(bad)
            with self.assertRaises(ValueError):
                anchors.live_count_distribution(bad)
        nonuniform = tuple(0.5 if i % 2 == 0 else 0.6 for i in range(anchors.SLOTS))
        with self.assertRaises(ValueError):
            anchors.live_count_distribution(nonuniform)
        for bad in (-0.1, 1.0, float("nan")):
            with self.assertRaises(ValueError):
                anchors.slot_effort(bad)
        for cap in (1, 3, 32, True, "4"):
            with self.assertRaises(ValueError):
                anchors.restored_branch_polynomial(cap)
            with self.assertRaises(ValueError):
                anchors.recovery_q_polynomial(cap)
        with self.assertRaises(ValueError):
            anchors.normal_level_polynomials(0.995, -1)
        for bad in (-0.01, 1.01, float("nan")):
            with self.assertRaises(ValueError):
                anchors.eligibility_probability(bad, 0.995)
        with self.assertRaises(ValueError):
            anchors.nominal_with_recovery(0.98, 0.01, 0.9, float("nan"))
        with self.assertRaises(ValueError):
            anchors.break_even_eta(0.98, 0.99, 0.01, 0.0)

    def test_all_short_anchor_values_within_tolerance(self):
        # Guard the complete study.json settlement at the declared tolerance.
        checks = []
        nominal = STUDY["analytical_model"]["anchors"]
        for policy, key in (("P0", "v4"), ("P1", "protect_six"), ("P2", "protect_seven")):
            checks.append(
                abs(
                    anchors.slot_nominal_probability(anchors.policy_yields(policy))
                    - nominal[key]
                )
            )
            checks.append(
                abs(
                    anchors.live_count_nominal_probability(anchors.policy_yields(policy))
                    - nominal[key]
                )
            )
        checks.append(abs(anchors.eligibility_probability() - nominal["eligible"]))
        for item in nominal["recovery"]:
            checks.append(abs(anchors.recovery_q_polynomial(item["cap"]) - item["q"]))
            checks.append(abs(anchors.recovery_q_live_count(item["cap"]) - item["q"]))
        self.assertTrue(all(diff <= TOL for diff in checks), max(checks))


if __name__ == "__main__":
    unittest.main()
