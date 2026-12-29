import unittest
from math import fsum, prod

from simulator.tree import PROFILES, SLOTS, distribution, hybrid_mc, mission


class TreeTests(unittest.TestCase):
    def test_mass_and_full_tree(self):
        for profile in PROFILES.values():
            d = distribution(profile)
            self.assertEqual(len(d), 65)
            self.assertAlmostEqual(fsum(d), 1, places=12)
            self.assertAlmostEqual(d[64], prod(profile), places=12)

    def test_missing_branch(self):
        for slot, maximum in [(0, 32), (1, 32), (2, 48), (5, 48), (125, 63)]:
            y = [1.0] * SLOTS
            y[slot] = 0
            self.assertEqual(distribution(y)[maximum], 1)

    def test_uniform_mean(self):
        d = distribution(PROFILES["uniform"])
        self.assertAlmostEqual(fsum(i * p for i, p in enumerate(d)), 1.96**6)

    def test_uniform_v3(self):
        self.assertAlmostEqual(mission(PROFILES["uniform"], 0)["nominal_lower"], .85174112)

    def test_early_v3(self):
        self.assertAlmostEqual(mission(PROFILES["early"], 0)["nominal_lower"], .95676174)

    def test_hybrid_and_outages(self):
        m = mission(PROFILES["hybrid"], .005)
        self.assertAlmostEqual(m["at_least_50"], .9871901487364356, places=13)
        self.assertAlmostEqual(m["defect_ceiling"], .00810298441493136, places=14)
        self.assertGreater(m["conditional_lower"], .95)
        self.assertLess(m["unconditional_lower"], .95)
        c = m["max_outage_for_95"]
        self.assertAlmostEqual(mission(PROFILES["hybrid"], c)["conditional_lower"], .95)

    def test_total_outage(self):
        self.assertEqual(mission(PROFILES["early"], 1)["with_outages"], 0)

    def test_mc(self):
        self.assertAlmostEqual(hybrid_mc(20000, 29)["estimate"], .98719, delta=.005)

    def test_input_checks(self):
        for y in ([.98], [-1] * 126, [float("nan")] * 126):
            with self.assertRaises(ValueError):
                distribution(y)
