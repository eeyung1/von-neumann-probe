import unittest

from simulator.v5 import challenges


class ChallengeTests(unittest.TestCase):
    def test_integrity_and_thresholds(self):
        challenges.verify_baseline()
        self.assertEqual(len(list(challenges.restart_limits())), 6)
        data = challenges.sensitivity()
        self.assertEqual(len(data["isolated_cap_eta_probability"]), 48)
        self.assertAlmostEqual(data["eligible_and_timely_sibling"], 0.00545932781246)

    def test_forced(self):
        results = dict(challenges.forced())
        self.assertEqual(results["two_g2"]["K"], 40)
        self.assertFalse(results["known_g1"]["attempted"])
        self.assertEqual(results["shared_bad_reference"]["defects"], [3, 5])
        self.assertEqual(results["depot_and_power"]["missed"], [3, 4, 5, 6])
        self.assertEqual(results["failed_repair"]["capacity"], 0)
        self.assertTrue(results["undetected"]["eligible"])

    def test_prepositioned_external_stock(self):
        results = list(challenges.reserves())
        self.assertEqual(len(results), 24)
        for row in results:
            self.assertEqual(row["unused_kg"] + row["consumed_kg"], row["external_kg"])
            if row["failures"] == (4,):
                self.assertEqual(row["K"], 48 if row["store"] == "none" else 56)
