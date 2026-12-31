import unittest

from simulator.v5 import exact


class ExactChecks(unittest.TestCase):
    def test_known_count_probabilities(self):
        expected = exact.INPUTS["anchors"]
        for policy, key in zip(("P0", "P1", "P2"), ("v4", "protect_six", "protect_seven")):
            t = exact.terms(policy, defect=0, outage=0)
            self.assertAlmostEqual(t.probability(exact.early_yields(policy)), expected[key], 12)

    def test_all_rescue_positions_and_comparator(self):
        # At 1080 h, P4 is unable to improve on P0. The protected G3
        # first child remains present in every cap-eight rescue.
        self.assertEqual(exact.terms("P0"), exact.terms("P4"))
        self.assertEqual(exact.terms("P6", recovery=0), exact.terms("P2"))
        self.assertEqual(exact.terms("P3").rescue[1::2], (0, 0))
        self.assertGreater(min(exact.terms("P5").rescue), 0)
        for value in exact.terms("P6").rescue:
            self.assertAlmostEqual(value, exact.terms("P6").rescue[0], 14)

    def test_isolated_p0_recovery_anchor(self):
        t = exact.terms("P5", defect=0, outage=0, recovery=1)
        anchor = next(r for r in exact.INPUTS["anchors"]["recovery"] if r["cap"] == 8)
        self.assertAlmostEqual(t.probability(exact.early_yields("P5")), anchor["max_nominal"], 12)

    def test_no_success_through_two_lost_branches_or_certain_defect(self):
        t = exact.terms("P6")
        for yields in ((0,1,1,1,1,1), (1,1,0,0,1,1)):
            self.assertEqual(t.probability(yields), 0)
        for kw in (dict(outage=1), dict(defect=1)):
            self.assertEqual(exact.terms("P6", **kw).probability((1,)*6), 0)
        with self.assertRaises(ValueError):
            t.probability((1,)*5)

    def test_full_published_matrix(self):
        rows = exact.audit()
        self.assertEqual(len({(r["hardware"], r["policy"]) for r in rows}), 21)
        # Broad regression check on fixed draws, not an inferential criterion.
        self.assertLess(max(abs(r["standardized_error"]) for r in rows), 5)
