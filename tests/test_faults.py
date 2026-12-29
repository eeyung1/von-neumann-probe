import unittest
from math import fsum

from simulator.faults import (VECTORS, both, calibration, enumerate_model,
                              groups, proposal, sample, target)


class FaultTests(unittest.TestCase):
    def test_normalization_and_support(self):
        pairs = [(a, b) for a in VECTORS for b in VECTORS]
        self.assertEqual(len(pairs), 1024)
        self.assertGreater(min(proposal(*ab) for ab in pairs), 0)
        self.assertAlmostEqual(fsum(proposal(*ab) for ab in pairs), 1)
        for rho in (0, .001, .01, 1):
            self.assertAlmostEqual(fsum(target(*ab, .03, rho) for ab in pairs), 1)

    def test_enumeration_vs_formula(self):
        for rho in (0, .001, .01, .25, 1):
            m = enumerate_model(.03, rho)
            self.assertAlmostEqual(m["both"], m["analytic"], places=16)
            self.assertAlmostEqual(m["split"] + 2 * m["both"], 2 * m["single"], places=15)

    def test_copied_sets(self):
        m = enumerate_model(.03, 1)
        self.assertEqual(m["split"], 0)
        self.assertAlmostEqual(m["both"], m["single"])
        self.assertIsNone(m["recovery_fraction_required"])

    def test_independent_anchor(self):
        m = enumerate_model(.03, 0)
        self.assertAlmostEqual(m["both"], 6.656183281764e-8, places=18)
        self.assertEqual(m["trials_for_one_95"], 45006757)
        self.assertAlmostEqual(m["recovery_fraction_required"], .03087094406)

    def test_proposal_grouping(self):
        self.assertEqual(sum(groups().values()), 1536)
        self.assertEqual(sum(both(a, b) for a in VECTORS for b in VECTORS), 256)
        for rho in (0, .001, .01):
            weighted = fsum(proposal(a, b) * (target(a, b, .03, rho) / proposal(a, b))
                            for a in VECTORS for b in VECTORS if both(a, b))
            self.assertAlmostEqual(weighted, enumerate_model(.03, rho)["both"], places=18)

    def test_sampler(self):
        for rho, row in zip([0, .01], sample(.03, [0, .01], 100000, 29)):
            self.assertLess(abs(row["estimate"] - enumerate_model(.03, rho)["both"]), 5 * row["se"])

    def test_calibration(self):
        row = calibration(.03, [.001], 5000, 500, 29)[0]
        self.assertLess(abs(row["relative_bias"]), .015)
        self.assertTrue(.88 < row["coverage"] < 1)
