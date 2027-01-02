import copy
import json
import unittest

from research.v6.phase22 import audit


class Evidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(audit.COUNTS.read_text())
        cls.results = audit.verify(cls.data)

    def test_pair_corruption(self):
        data = copy.deepcopy(self.data)
        data["pairs"]["g2"]["degraded"]["planned"]["full"][2] += 1
        with self.assertRaises(ValueError):
            audit.paired_check(data)

    def test_strata_and_counts(self):
        rows = self.data["counts"]["adaptive"]["degraded"]["steeper"]["miss_G2"].copy()
        rows["1h_G3"] = [200001]*4
        with self.assertRaises(ValueError):
            audit.endpoints(rows)
        del rows["1h_G3"]
        with self.assertRaises(ValueError):
            audit.endpoints(rows)

    def test_population(self):
        self.assertEqual(len(self.results), 7560)
        for rule in audit.RULES:
            for arm in audit.ARMS:
                group = [v for k, v in self.results.items() if k[0] == rule and k[2:4] == arm]
                self.assertEqual(len(group), 210)
                for row in group:
                    self.assertLessEqual(row["lower"], row["rate"])
                    self.assertLessEqual(row["rate"], row["upper"])

    def test_reported_bounds(self):
        summaries = {"control": (2494, 2, .9479118089, .9477127295),
                     "g2": (2520, 0, .9684191004, .9683000074),
                     "adaptive": (2520, 0, .9699872928, .9698743608)}
        for policy, (passed, below, minimum, adverse) in summaries.items():
            rows = [x for k, x in self.results.items() if k[0] == policy]
            self.assertEqual(sum(x["status"] == "pass" for x in rows), passed)
            self.assertEqual(sum(x["status"] == "below" for x in rows), below)
            self.assertAlmostEqual(min(x["lower"] for x in rows), minimum, places=9)
            self.assertAlmostEqual(min(x["adverse"] for x in rows), adverse, places=9)

    def test_matched_comparison(self):
        separated = 0
        for (rule, *key), row in self.results.items():
            if rule == "adaptive":
                control = self.results[("control", *key)]
                targeted = self.results[("g2", *key)]
                self.assertGreater(row["lower"]-control["upper"], .018)
                self.assertGreater(targeted["lower"]-control["upper"], .017)
                self.assertGreater(row["rate"], targeted["rate"])
                separated += row["lower"] > targeted["upper"]
        self.assertEqual(separated, 934)
