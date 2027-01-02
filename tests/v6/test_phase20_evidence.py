import json
import unittest

from research.v6.phase20 import audit, recovery


class Evidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(audit.COUNTS.read_text())
        cls.grid = audit.verify(cls.data)
        cls.secondary = recovery.verify(cls.data, cls.grid)

    def test_all_reports(self):
        self.assertEqual(len(self.grid), 1470)
        self.assertEqual(len(self.secondary), 1470)

    def test_missing_stratum_or_invalid_count(self):
        rows = self.data["counts"]["nominal"]["1.0"].copy()
        with self.assertRaises(ValueError):
            audit.intervals(dict(rows, none=[2000001]*4))
        del rows["20h_G4"]
        with self.assertRaises(ValueError):
            audit.intervals(rows)

    def test_restart_bound(self):
        # Enumerate finite populations with assignment and potential success
        # sets of known size. Their smallest possible overlap is sharp.
        for p in range(11):
            for k in range(11):
                overlap = len(set(range(p)) & set(range(10-k, 10)))
                self.assertAlmostEqual(recovery.intersection(p/10, k/10), overlap/10)
        for key, value in self.secondary.items():
            if key[2] == "paired":
                self.assertAlmostEqual(value, self.grid[key]["lower"])

    def test_reported_limits(self):
        summary = {}
        for r in audit.RATES:
            rows = {k: x for k, x in self.grid.items() if k[1] == r}
            self.assertEqual(len(rows), 210)
            worst = min(rows, key=lambda k: rows[k]["lower"])
            self.assertEqual(worst, ("degraded", r, "combined", "combined"))
            summary[r] = (sum(x["status"] == "pass" for x in rows.values()),
                          sum(self.secondary[key] >= .95 for key in rows))
        self.assertEqual(list(summary.values()), [(210, 210)]*4+[(210, 209), (200, 200), (149, 149)])
        primary = "degraded", "1.0", "combined", "combined"
        self.assertAlmostEqual(self.grid[primary]["lower"], .9522957270, places=9)
        self.assertAlmostEqual(self.secondary[primary], .9521150316, places=9)
