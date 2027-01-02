from collections import Counter
import json
import unittest

from research.v6.phase21 import audit


class Evidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(audit.COUNTS.read_text())
        cls.results = audit.verify(cls.data)

    def test_intervals(self):
        rows = self.data["counts"]["degraded"]["planned"]["full"].copy()
        rows["none"] = [0, 1000000, 0, 1]
        cell = audit.endpoints(rows)["none"]
        self.assertEqual((cell[1, 0], cell[2, 1]), (0., 1.))
        rows["20h_G2"] = [200001]*4
        with self.assertRaises(ValueError):
            audit.endpoints(rows)
        del rows["20h_G2"]
        with self.assertRaises(ValueError):
            audit.endpoints(rows)

    def test_outcomes(self):
        self.assertEqual(len(self.results), 2520)
        for name, price in audit.ARMS:
            group = {k: v for k, v in self.results.items() if k[1:3] == (name, price)}
            self.assertEqual(len(group), 210)
            self.assertEqual(min(group, key=lambda k: group[k]["lower"]),
                             ("degraded", name, price, "combined", "combined"))
            statuses = Counter(x["status"] for x in group.values())
            extra = int(price == "steeper")
            if name == "miss_G2":
                self.assertEqual(statuses, {"below": 1, "inconclusive": 9+extra, "pass": 200-extra})
                for (s, _, _, w, c), row in group.items():
                    uniform = self.results[s, "uniform", price, w, c]
                    self.assertGreater(uniform["lower"]-row["upper"], .00124)
            elif name == "miss_G3":
                self.assertEqual(statuses, {"pass": 209-extra, "inconclusive": 1+extra})
            else:
                self.assertEqual(statuses, {"pass": 210})
            self.assertEqual(sum(x["adverse"] >= .95 for x in group.values()), statuses["pass"])

    def test_exogenous_mixture(self):
        for field, expected in (("lower", .510032), ("adverse", .462054)):
            p = audit.mixture_limit(self.results, field)
            self.assertAlmostEqual(p, expected, places=6)
            def minimum(q):
                return min((1-q)*v[field]+q*self.results[s, "miss_G2", price, w, c][field]
                           for (s, r, price, w, c), v in self.results.items() if r == "full")
            self.assertAlmostEqual(minimum(p), .95)
            self.assertGreaterEqual(minimum(.45), .95)
            self.assertLess(minimum(p+.0001), .95)
