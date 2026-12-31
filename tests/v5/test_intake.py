"""Invented records only. No evaluation outcome fixture is needed."""
import unittest

from simulator.v5 import intake

PLAN = (intake.TEMPLATES / "assignment.csv").read_bytes() + (
    b"a,S1,B1,X1,calibration,C,P6,3,assembly,log1\n"
    b"b,S1,B1,X1,calibration,C,P6,4,assembly,log1\n"
    b"c,S2,B2,X2,evaluation,C,P6,4,assembly,log2\n")
ROWS = (intake.TEMPLATES / "calibration.csv").read_bytes() + (
    b"a,failed,100,2,10,1,damage,95,5,released,8,140,1,5,1,good,blind1,R1,V1,G2,3\n"
    b"b,missing,?,?,?,?,?,?,?,unknown,?,?,?,?,?,unknown,?,?,?,?,?\n")


class IntakeChecks(unittest.TestCase):
    def test_denominator_preserves_missing_and_recovered(self):
        r = intake.summarize(PLAN, ROWS, "batch")
        self.assertEqual((r["eligible"], r["held_out_assignments"]), (2, 1))
        group, = r["strata"]
        self.assertEqual(group["first_release_range"], [0., .5])
        self.assertEqual(group["counts"]["recovery_released"], 1)
        self.assertEqual(group["counts"]["unknown_first_hours"], 1)

    def test_no_split_leakage(self):
        for old, new in ((b"B2", b"B1"), (b"X2", b"X1"), (b"S2", b"S1")):
            with self.assertRaisesRegex(ValueError, "crosses"):
                intake.summarize(PLAN.replace(old, new), ROWS, "site")
        self.assertEqual(intake.summarize(PLAN.replace(b"S2", b"S1"), ROWS, "batch")["eligible"], 2)
        with self.assertRaisesRegex(ValueError, "holdout"):
            intake.summarize(PLAN, ROWS.replace(b"b,missing", b"c,missing"), "batch")

    def test_omissions_duplicates_bad_labels_and_times(self):
        for raw in [ROWS.rsplit(b"\n", 2)[0], ROWS.replace(b"b,missing", b"a,missing"),
                    ROWS.replace(b"blind1", b"?"), ROWS.replace(b",140,", b",99,"),
                    ROWS.replace(b",140,", b",1201,"), ROWS.replace(b",G2,", b",?,"),
                    ROWS.replace(b",100,", b",nan,"), ROWS.replace(b",100,", b",-1,"),
                    ROWS.replace(b",95,5,", b",95,6,"),
                    ROWS.replace(b",failed,", b",released,")]:
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                intake.summarize(PLAN, raw, "batch")

    def test_observed_overruns_are_retained(self):
        raw = ROWS.replace(b"100,2,10,1,", b"100,100,20000,28,")
        group, = intake.summarize(PLAN, raw, "site")["strata"]
        for field in ("over_kg", "over_kwh", "over_kw"):
            self.assertEqual(group["counts"][field], 1)
