import json
import unittest

from benchmarks.__main__ import compare
from simulator.__main__ import CONFIG, validate
from simulator.recovery import budget, decide, split_tail, stress


class RecoveryTests(unittest.TestCase):
    def test_three_designs(self):
        self.assertEqual([budget(m)["cycles"] for m in (99.98, 95, 97.5)], [7, 3, 5])

    def test_capped_cycle(self):
        b = budget(97.5)
        self.assertEqual((b["cycle_kwh"], b["cycle_hours"]), (215, 16.4))
        self.assertEqual((b["remaining_kwh"], b["remaining_hours"]), (86.54, 38))
        self.assertEqual(budget(97.5, 30)["remaining_hours"], 40)

    def test_limits(self):
        for m, p in [(101, 25), (97, 0), (80, 25)]:
            with self.assertRaises(ValueError):
                budget(m, p)
        self.assertEqual(budget(97.5, 1)["cycles"], 0)

    def test_quarantine(self):
        for args in [(31, 31, 0, True, 1, 1), (0, 31, None, True, 1, 1),
                     (0, 0, 0, False, 1, 1), (0, 0, 0, True, 121, 1), (0, 0, 0, True, 1, 1162)]:
            self.assertEqual(decide(*args), "quarantine")

    def test_verified_reference(self):
        self.assertEqual(decide(31, 0, 0, True, 82, 1075), "verified_candidate")

    def test_fixture_counts(self):
        c = json.loads(CONFIG.read_text())
        result = stress(c["stress_cases"], .03, 29)
        self.assertEqual(sum(x["injections"] for x in result.values()), 1000)
        self.assertEqual(sum(x["quarantine"] for x in result.values()), 1250)
        self.assertEqual(sum(x["verified_candidate"] for x in result.values()), 1000)

    def test_split_null(self):
        self.assertGreater(split_tail(40), .05)
        self.assertLess(split_tail(41), .05)

    def test_bad_config(self):
        c = json.loads(CONFIG.read_text())
        for k, v in [("tree_trials", 1), ("seed", False), ("component_fault", 0),
                    ("copy_probabilities", [1.01]), ("stress_cases", {}),
                    ("outage_per_generation", float("nan"))]:
            with self.assertRaises(ValueError):
                validate({**c, k:v})

    def test_regression_guard(self):
        for got in ({"a":[True]}, {"a":[2]}, {"a":[]}, {}, {"a":[1.0001]}):
            with self.assertRaises(ValueError):
                compare(got, {"a":[1.0]})
