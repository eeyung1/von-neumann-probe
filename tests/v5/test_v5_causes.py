"""Synthetic fixtures for V5.2 common causes and shared verification.

Every marginal, seed, batch, depot, workshop, reference, verifier and vote
probability in these tests is a clearly labelled synthetic input.  They test
dependence accounting and error classification, not measured reliability.
"""

import json
import unittest
from pathlib import Path
from random import Random

from simulator.v5 import causes

STUDY_PATH = Path(__file__).resolve().parents[2] / "research" / "v5" / "study.json"
STUDY = json.loads(STUDY_PATH.read_text(encoding="utf-8"))
SEED = 20261231


class StudyAlignmentTests(unittest.TestCase):
    def test_constants_match_study_plan(self):
        challenges = STUDY["challenges"]
        self.assertEqual(
            tuple(challenges["outage_marginals"]), causes.OUTAGE_MARGINALS
        )
        self.assertEqual(
            tuple(challenges["outage_models"]), causes.OUTAGE_MODELS
        )
        self.assertEqual(
            tuple(challenges["shared_causes"]), causes.SHARED_CAUSES
        )
        self.assertEqual(
            tuple(challenges["assessment_group_sizes"]),
            causes.ASSESSMENT_GROUP_SIZES,
        )
        self.assertEqual(causes.GENERATIONS, STUDY["objective"]["generations"])


class OutageModelTests(unittest.TestCase):
    def test_analytic_survival_formulas(self):
        for marginal in causes.OUTAGE_MARGINALS:
            independent = causes.analytic_survival(
                marginal, "independent_generations"
            )
            one_mission = causes.analytic_survival(
                marginal, "one_mission_draw"
            )
            self.assertAlmostEqual(independent, (1.0 - marginal) ** 6, places=15)
            self.assertAlmostEqual(one_mission, 1.0 - marginal, places=15)
        self.assertEqual(
            causes.analytic_survival(0.0, "independent_generations"), 1.0
        )
        self.assertEqual(causes.analytic_survival(0.0, "one_mission_draw"), 1.0)
        for marginal in (0.005, 0.006):
            self.assertGreater(
                causes.analytic_survival(marginal, "one_mission_draw"),
                causes.analytic_survival(marginal, "independent_generations"),
            )

    def test_simulated_survival_matches_analytic_and_repeats(self):
        table = causes.outage_comparison_table(30000, SEED)
        self.assertEqual(
            tuple(row["marginal"] for row in table), causes.OUTAGE_MARGINALS
        )
        for row in table:
            self.assertTrue(row["synthetic"])
            self.assertEqual(row["trials"], 30000)
            independent = row["independent_generations"]
            one_mission = row["one_mission_draw"]
            for record in (independent, one_mission):
                self.assertTrue(record["synthetic"])
                self.assertEqual(record["trials"], 30000)
                self.assertAlmostEqual(
                    record["estimate"],
                    record["survivals"] / record["trials"],
                    places=15,
                )
                self.assertAlmostEqual(
                    record["estimate"], record["analytic"], delta=0.01
                )
                self.assertAlmostEqual(
                    record["absolute_error"],
                    abs(record["estimate"] - record["analytic"]),
                    places=15,
                )
            self.assertAlmostEqual(
                row["analytic_gap"],
                one_mission["analytic"] - independent["analytic"],
                places=15,
            )
            self.assertAlmostEqual(
                row["estimate_gap"],
                one_mission["estimate"] - independent["estimate"],
                places=15,
            )
            if row["marginal"] == 0.0:
                self.assertEqual(independent["estimate"], 1.0)
                self.assertEqual(one_mission["estimate"], 1.0)
            else:
                self.assertGreater(one_mission["estimate"], independent["estimate"])
                self.assertGreater(row["analytic_gap"], 0.0)
        self.assertEqual(table, causes.outage_comparison_table(30000, SEED))
        self.assertNotEqual(table, causes.outage_comparison_table(30000, SEED + 1))

    def test_outage_validation(self):
        for bad in (-0.001, 1.001, True, float("nan"), "0.1"):
            with self.assertRaises(ValueError):
                causes.analytic_survival(bad, "independent_generations")
        with self.assertRaises(ValueError):
            causes.analytic_survival(0.005, "shared")
        with self.assertRaises(ValueError):
            causes.simulate_outage_survival(0.005, "shared", 10, SEED)
        with self.assertRaises(ValueError):
            causes.simulate_outage_survival(0.005, "one_mission_draw", 0, SEED)
        with self.assertRaises(ValueError):
            causes.simulate_outage_survival(
                0.005, "one_mission_draw", True, SEED
            )
        with self.assertRaises(ValueError):
            causes.simulate_outage_survival(
                0.005, "one_mission_draw", 10, "seed"
            )


def _attempt(
    attempt_id,
    *,
    batch="B1",
    depot=False,
    power=False,
    reference="R1",
    verifier="V1",
):
    return causes.SyntheticAttempt(
        attempt_id=attempt_id,
        batch=batch,
        uses_depot=depot,
        uses_power=power,
        reference=reference,
        verifier=verifier,
    )


def _explicit_attempts():
    return (
        _attempt("a1", batch="B1", depot=True, power=True, reference="R1", verifier="V1"),
        _attempt("a2", batch="B1", depot=False, power=False, reference="R2", verifier="V2"),
        _attempt("a3", batch="B2", depot=True, power=False, reference="R1", verifier="V2"),
        _attempt("a4", batch="B2", depot=False, power=True, reference="R2", verifier="V1"),
        _attempt("a5", batch="B1", depot=True, power=True, reference="R2", verifier="V1"),
    )


class SharedCauseTests(unittest.TestCase):
    def test_force_all_six_shared_causes(self):
        attempts = _explicit_attempts()
        effects = causes.force_all_shared_causes(attempts)
        self.assertEqual(tuple(effects), causes.SHARED_CAUSES)
        expected = {
            "batch": ("a1", "a2", "a5"),
            "depot": ("a1", "a3", "a5"),
            "power": ("a1", "a4", "a5"),
            "reference": ("a1", "a3"),
            "verifier": ("a1", "a4", "a5"),
            "depot_and_power": ("a1", "a3", "a4", "a5"),
        }
        for cause, affected in expected.items():
            effect = effects[cause]
            self.assertTrue(effect["synthetic"])
            self.assertTrue(effect["forced"])
            self.assertEqual(effect["cause"], cause)
            self.assertEqual(effect["affected_attempt_ids"], affected)
            self.assertEqual(effect["affected_count"], len(affected))
            self.assertEqual(
                effect["unaffected_count"], len(attempts) - len(affected)
            )
            self.assertFalse(
                set(effect["affected_attempt_ids"])
                & set(effect["unaffected_attempt_ids"])
            )
        self.assertEqual(effects["batch"]["target"], "B1")
        self.assertEqual(effects["reference"]["target"], "R1")
        self.assertEqual(effects["verifier"]["target"], "V1")
        joint = effects["depot_and_power"]
        self.assertEqual(joint["depot_affected"], 3)
        self.assertEqual(joint["power_affected"], 3)
        self.assertEqual(joint["both_depot_and_power"], 2)
        depot_ids = set(effects["depot"]["affected_attempt_ids"])
        power_ids = set(effects["power"]["affected_attempt_ids"])
        self.assertEqual(
            set(joint["affected_attempt_ids"]), depot_ids | power_ids
        )

    def test_explicit_targets_and_validation(self):
        attempts = _explicit_attempts()
        self.assertEqual(
            causes.force_shared_cause("batch", attempts, target="B2")[
                "affected_attempt_ids"
            ],
            ("a3", "a4"),
        )
        self.assertEqual(
            causes.force_shared_cause("reference", attempts, target="R2")[
                "affected_attempt_ids"
            ],
            ("a2", "a4", "a5"),
        )
        self.assertEqual(
            causes.force_shared_cause("verifier", attempts, target="V2")[
                "affected_attempt_ids"
            ],
            ("a2", "a3"),
        )
        with self.assertRaises(ValueError):
            causes.force_shared_cause("batch", attempts, target="missing")
        with self.assertRaises(ValueError):
            causes.force_shared_cause("unknown", attempts)
        with self.assertRaises(ValueError):
            causes.force_shared_cause("depot", attempts, target="B1")
        with self.assertRaises(ValueError):
            causes.force_shared_cause("depot", ())
        with self.assertRaises(TypeError):
            causes.force_shared_cause("depot", ("not-an-attempt",))

    def test_synthetic_attempts_are_deterministic_and_labelled(self):
        first = causes.synthetic_attempts(7, 15)
        second = causes.synthetic_attempts(7, 15)
        self.assertEqual(first, second)
        self.assertEqual(len(first), 15)
        self.assertEqual(len({item.attempt_id for item in first}), 15)
        self.assertTrue(all(item.attempt_id.startswith("synthetic-") for item in first))
        effects = causes.force_all_shared_causes(first)
        self.assertEqual(tuple(effects), causes.SHARED_CAUSES)
        for effect in effects.values():
            self.assertTrue(effect["synthetic"])
            self.assertGreater(effect["affected_count"], 0)
        self.assertNotEqual(first, causes.synthetic_attempts(8, 15))

    def test_shared_cause_draw_span(self):
        attempts = _explicit_attempts()
        record = causes.simulate_shared_cause_draws(
            "batch", attempts, 0.5, 20000, SEED
        )
        self.assertTrue(record["synthetic"])
        self.assertEqual(record["cause"], "batch")
        self.assertEqual(record["target"], "B1")
        self.assertEqual(record["affected_attempts_per_active_mission"], 3)
        self.assertEqual(
            record["outage_attempts"],
            3 * record["active_missions"],
        )
        self.assertAlmostEqual(
            record["active_missions"] / 20000, 0.5, delta=0.02
        )
        self.assertAlmostEqual(
            record["mean_outages_per_mission"],
            record["outage_attempts"] / 20000,
            places=15,
        )
        self.assertEqual(
            record,
            causes.simulate_shared_cause_draws("batch", attempts, 0.5, 20000, SEED),
        )
        never = causes.simulate_shared_cause_draws(
            "depot_and_power", attempts, 0.0, 100, SEED
        )
        always = causes.simulate_shared_cause_draws(
            "depot_and_power", attempts, 1.0, 100, SEED
        )
        self.assertEqual(never["outage_attempts"], 0)
        self.assertEqual(always["outage_attempts"], 400)
        with self.assertRaises(ValueError):
            causes.simulate_shared_cause_draws(
                "batch", attempts, 1.5, 10, SEED
            )


class VerificationCheckTests(unittest.TestCase):
    def _deterministic_parameters(self):
        return causes.VerificationParameters(
            good_accept=0.0,
            defect_accept=0.0,
            bad_reference_good_accept=0.0,
            bad_reference_defect_accept=1.0,
            reference_bad_probability=1.0,
        )

    def test_majority_and_outcome_classification(self):
        self.assertTrue(causes.majority_accept((True, True, True, False, False)))
        self.assertFalse(causes.majority_accept((True, True, False, False, False)))
        with self.assertRaises(ValueError):
            causes.majority_accept((True, False))
        self.assertEqual(
            causes.classify_outcome(ground_truth_good=False, accepted=True),
            {
                "false_accept": True,
                "false_reject": False,
                "missed_opportunity": False,
                "withheld_defective": False,
                "true_accept": False,
                "true_reject": False,
            },
        )
        self.assertTrue(
            causes.classify_outcome(ground_truth_good=True, accepted=False)[
                "false_reject"
            ]
        )
        missed = causes.classify_outcome(
            ground_truth_good=True, accepted=False, available=False
        )
        self.assertTrue(missed["missed_opportunity"])
        self.assertFalse(missed["false_reject"])
        self.assertFalse(missed["false_accept"])
        withheld = causes.classify_outcome(
            ground_truth_good=False, accepted=False, available=False
        )
        self.assertTrue(withheld["withheld_defective"])
        self.assertFalse(withheld["false_accept"])
        with self.assertRaises(TypeError):
            causes.classify_outcome(ground_truth_good=1, accepted=False)

    def test_forced_bad_reference_breaks_both_five_member_checks(self):
        params = self._deterministic_parameters()
        defect = causes.assess_candidate(
            ground_truth_good=False,
            reference_mode="shared_bad",
            rng=Random(1),
            parameters=params,
            forced_reference_bad=True,
        )
        self.assertTrue(defect.synthetic)
        self.assertEqual(len(defect.reference_bad_flags), 10)
        self.assertTrue(all(defect.reference_bad_flags))
        self.assertEqual(defect.votes, ((True,) * 5, (True,) * 5))
        self.assertEqual(defect.check_accepts, (True, True))
        self.assertTrue(defect.dual_accept)
        self.assertTrue(defect.single_accept)
        outcome = causes.classify_outcome(
            ground_truth_good=False, accepted=defect.dual_accept
        )
        self.assertTrue(outcome["false_accept"])
        self.assertFalse(outcome["false_reject"])

        good = causes.assess_candidate(
            ground_truth_good=True,
            reference_mode="shared_bad",
            rng=Random(1),
            parameters=params,
            forced_reference_bad=True,
        )
        self.assertEqual(good.votes, ((False,) * 5, (False,) * 5))
        self.assertEqual(good.check_accepts, (False, False))
        self.assertFalse(good.dual_accept)
        outcome = causes.classify_outcome(
            ground_truth_good=True, accepted=good.dual_accept
        )
        self.assertTrue(outcome["false_reject"])
        self.assertFalse(outcome["false_accept"])

        unavailable = causes.assess_candidate(
            ground_truth_good=True,
            reference_mode="shared_bad",
            rng=Random(1),
            parameters=params,
            available=False,
        )
        self.assertFalse(unavailable.available)
        self.assertEqual(unavailable.reference_bad_flags, ())
        self.assertEqual(unavailable.votes, ((), ()))
        self.assertFalse(unavailable.dual_accept)
        outcome = causes.classify_outcome(
            ground_truth_good=True,
            accepted=unavailable.dual_accept,
            available=unavailable.available,
        )
        self.assertTrue(outcome["missed_opportunity"])
        self.assertFalse(outcome["false_reject"])

    def test_independent_vs_shared_bad_reference_cohorts(self):
        params = causes.VerificationParameters(reference_bad_probability=0.1)
        comparison = causes.compare_five_member_checks(
            20000,
            SEED,
            defect_rate=0.5,
            unavailable_rate=0.05,
            parameters=params,
        )
        self.assertTrue(comparison["synthetic"])
        self.assertEqual(comparison["groups"], (5, 5))
        independent = comparison["independent"]
        shared = comparison["shared_bad"]
        self.assertEqual(independent["reference_mode"], "independent")
        self.assertEqual(shared["reference_mode"], "shared_bad")
        # Paired truth and availability: only reference draws differ.
        self.assertEqual(independent["good_count"], shared["good_count"])
        self.assertEqual(independent["defective_count"], shared["defective_count"])
        self.assertEqual(
            independent["unavailable_count"], shared["unavailable_count"]
        )
        self.assertEqual(
            independent["good_count"] + independent["defective_count"], 20000
        )
        self.assertGreater(independent["unavailable_count"], 0)
        self.assertGreater(independent["reference_bad_member_draws"], 0)
        self.assertGreater(shared["reference_bad_member_draws"], 0)

        for cohort in (independent, shared):
            good_count = cohort["good_count"]
            defective_count = cohort["defective_count"]
            unavailable = cohort["unavailable_count"]
            for rule, counts in cohort["metrics"].items():
                self.assertEqual(
                    counts["false_accept"]
                    + counts["true_reject"]
                    + counts["withheld_defective"],
                    defective_count,
                    rule,
                )
                self.assertEqual(
                    counts["false_reject"]
                    + counts["true_accept"]
                    + counts["missed_opportunity"],
                    good_count,
                    rule,
                )
                self.assertEqual(
                    counts["missed_opportunity"]
                    + counts["withheld_defective"],
                    unavailable,
                    rule,
                )
                rates = cohort["rates"][rule]
                self.assertAlmostEqual(
                    rates["false_accept"],
                    counts["false_accept"] / defective_count,
                    places=15,
                )
                self.assertAlmostEqual(
                    rates["false_reject"],
                    counts["false_reject"] / good_count,
                    places=15,
                )
                self.assertAlmostEqual(
                    rates["missed_opportunity"],
                    counts["missed_opportunity"] / good_count,
                    places=15,
                )
            # A good opportunity withheld before assessment is not a false reject.
            self.assertGreater(cohort["metrics"]["dual"]["missed_opportunity"], 0)

        # A shared bad reference makes both checks agree and both be wrong.
        self.assertGreater(
            shared["metrics"]["dual"]["false_accept"],
            10 * independent["metrics"]["dual"]["false_accept"],
        )
        self.assertGreater(
            shared["metrics"]["dual"]["false_reject"],
            independent["metrics"]["dual"]["false_reject"],
        )
        self.assertGreater(
            shared["metrics"]["check_1"]["false_accept"],
            independent["metrics"]["check_1"]["false_accept"],
        )
        self.assertGreater(
            comparison["deltas"]["dual_false_accept_shared_minus_independent"],
            0,
        )
        self.assertEqual(
            comparison["deltas"]["dual_missed_opportunity_shared_minus_independent"],
            0,
        )
        # Under independent references the dual check cuts false accepts and
        # increases false rejects relative to either single five-member check.
        self.assertLess(
            independent["metrics"]["dual"]["false_accept"],
            independent["metrics"]["check_1"]["false_accept"],
        )
        self.assertLess(
            independent["metrics"]["dual"]["false_accept"],
            independent["metrics"]["check_2"]["false_accept"],
        )
        self.assertGreater(
            independent["metrics"]["dual"]["false_reject"],
            independent["metrics"]["check_1"]["false_reject"],
        )
        # Deterministic replay.
        self.assertEqual(
            comparison,
            causes.compare_five_member_checks(
                20000,
                SEED,
                defect_rate=0.5,
                unavailable_rate=0.05,
                parameters=params,
            ),
        )

    def test_forced_reference_and_missed_opportunity_counts(self):
        params = causes.VerificationParameters(
            bad_reference_good_accept=0.0,
            bad_reference_defect_accept=0.95,
            reference_bad_probability=0.1,
        )
        defects = causes.simulate_verification_cohort(
            1000,
            SEED,
            "shared_bad",
            defect_rate=1.0,
            parameters=params,
            forced_reference_bad=True,
        )
        self.assertEqual(defects["defective_count"], 1000)
        self.assertEqual(defects["good_count"], 0)
        self.assertEqual(defects["reference_bad_member_draws"], 10000)
        self.assertGreater(defects["metrics"]["dual"]["false_accept"], 0)
        self.assertEqual(defects["metrics"]["dual"]["false_reject"], 0)
        self.assertEqual(defects["metrics"]["dual"]["missed_opportunity"], 0)

        goods = causes.simulate_verification_cohort(
            1000,
            SEED,
            "independent",
            defect_rate=0.0,
            parameters=params,
            forced_reference_bad=True,
        )
        self.assertEqual(goods["good_count"], 1000)
        self.assertEqual(goods["reference_bad_member_draws"], 10000)
        self.assertEqual(goods["metrics"]["dual"]["false_reject"], 1000)
        self.assertEqual(goods["metrics"]["dual"]["false_accept"], 0)
        self.assertEqual(goods["metrics"]["dual"]["missed_opportunity"], 0)

        unavailable = causes.simulate_verification_cohort(
            1000,
            SEED,
            "shared_bad",
            defect_rate=0.0,
            unavailable_rate=1.0,
            parameters=params,
        )
        self.assertEqual(unavailable["unavailable_count"], 1000)
        self.assertEqual(unavailable["reference_bad_member_draws"], 0)
        self.assertEqual(
            unavailable["metrics"]["dual"]["missed_opportunity"], 1000
        )
        self.assertEqual(unavailable["metrics"]["dual"]["false_reject"], 0)
        self.assertEqual(unavailable["metrics"]["dual"]["false_accept"], 0)

    def test_verification_validation(self):
        with self.assertRaises(ValueError):
            causes.VerificationParameters(good_accept=1.1)
        with self.assertRaises(ValueError):
            causes.VerificationParameters(reference_bad_probability=True)
        with self.assertRaises(ValueError):
            causes.assess_candidate(
                ground_truth_good=True,
                reference_mode="shared",
                rng=Random(1),
            )
        with self.assertRaises(TypeError):
            causes.assess_candidate(
                ground_truth_good=True,
                reference_mode="shared_bad",
                rng=Random(1),
                forced_reference_bad=1,
            )
        with self.assertRaises(TypeError):
            causes.assess_candidate(
                ground_truth_good=True,
                reference_mode="independent",
                rng=Random(1),
                parameters="default",
            )
        with self.assertRaises(ValueError):
            causes.simulate_verification_cohort(
                0, SEED, "independent"
            )
        with self.assertRaises(ValueError):
            causes.simulate_verification_cohort(
                10, SEED, "independent", defect_rate=1.5
            )
        with self.assertRaises(ValueError):
            causes.simulate_verification_cohort(
                10, SEED, "independent", unavailable_rate=-0.1
            )
        with self.assertRaises(ValueError):
            causes.compare_five_member_checks(10, SEED, defect_rate="half")


if __name__ == "__main__":
    unittest.main()
