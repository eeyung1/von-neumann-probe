"""Verify closed-form seed counts against a forward construction."""
import json
import unittest

from benchmarks.__main__ import compare
from research.v6.phase10.workshops.accounting import schedule
from research.v6.phase10.workshops.growth import (
    RESULT, natural_growth, report, seed_requirement)


def can_run(rows, seeds, team, delay, kg=None, kwh=None):
    """Build early whenever unspent contributions and resources suffice."""
    pending = [0]*(len(rows)+delay+1)
    people = grams = wh = 0
    for i, row in enumerate(rows):
        seeds += pending[i]
        if seeds < row["lanes"]:
            return False
        if i+1 == len(rows):
            return True
        people += row["builds"]
        grams += round(1000*(rows[i+1]["prior_free_kg"]-row["prior_free_kg"]))
        wh += round(1000*(rows[i+1]["prior_free_kwh"]-row["prior_free_kwh"]))
        while people >= team:
            if kg is not None:
                if grams < round(1000*kg) or wh < round(1000*kwh):
                    break
                grams -= round(1000*kg)
                wh -= round(1000*kwh)
            people -= team
            pending[i+delay+1] += 1


class CooperativeGrowth(unittest.TestCase):
    def test_counterexamples_and_bootstrap(self):
        self.assertEqual(natural_growth(1, 2, 5), [1, 2, 4, 8, 16, 32])
        self.assertEqual(natural_growth(2, 4, 5), [2, 3, 4, 6, 9, 13])
        self.assertEqual(natural_growth(1, 4, 5), [1]*6)
        seq = natural_growth(2, 4, 40)
        for a, b in zip(seq, seq[1:]):
            self.assertGreaterEqual(3*b, 4*a)
            self.assertLessEqual(2*b, 3*a)

    def test_construct_and_exclude_one_fewer(self):
        for binary in (True, False):
            rows = schedule(binary)["generations"]
            for team in (1, 2, 3, 4, 7):
                for delay in (0, 1, 2, 6):
                    for kg, kwh in ((None, None), (2.3, 1173.08), (5., 800.), (1., 3000.)):
                        n = seed_requirement(rows, team, delay, kg=kg, kwh=kwh)["initial_lines"]
                        self.assertTrue(can_run(rows, n, team, delay, kg, kwh))
                        self.assertFalse(can_run(rows, n-1, team, delay, kg, kwh))

    def test_boundaries(self):
        data = report()
        compare(data, json.loads(RESULT.read_text()))
        for key, expected in (("binary", [1, 17, 12, 22, 17, 25]),
                              ("flexible", [2, 16, 11, 21, 16, 24])):
            self.assertEqual([r["initial_lines"] for r in data[key]["count_only"]], expected)
        case = data["binary"]["pooled_slot_example"]
        self.assertEqual(case["at_limit"]["initial_lines"], 1)
        self.assertEqual(case["one_gram_more"]["initial_lines"], 2)
        self.assertEqual(case["one_kwh_more"]["initial_lines"], 2)
        self.assertAlmostEqual(data["flexible"]["final_gap_energy_kwh"], 25*(14400/13-1085.5))

    def test_reject_invalid_inputs(self):
        rows = schedule(True)["generations"]
        for bad in (0, -1, True, 1.5):
            with self.assertRaises(ValueError):
                natural_growth(1, bad, 2)
            with self.assertRaises(ValueError):
                seed_requirement(rows, bad)
        for bad in ({"delay": -1}, {"kg": 1}, {"kg": 1, "kwh": float("nan")}):
            with self.assertRaises(ValueError):
                seed_requirement(rows, 2, **bad)
