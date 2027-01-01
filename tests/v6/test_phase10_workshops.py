"""Check infrastructure bounds without claiming additional mission successes."""
import json
import unittest

from benchmarks.__main__ import compare
from research.v6.phase10.workshops.accounting import (
    RESULT, ancestry, material, report, schedule, terminal_ceiling)


class WorkshopAccounting(unittest.TestCase):
    def test_ancestry(self):
        self.assertEqual(ancestry(50), [2, 4, 7, 13, 25, 50])
        self.assertEqual(terminal_ceiling(100), 49)
        self.assertEqual(terminal_ceiling(101), 50)
        self.assertEqual(terminal_ceiling(5), 0)
        for i in range(1, 65):
            path = ancestry(i)
            self.assertTrue(all(2*a-1 <= b <= 2*a for a, b in zip(path, path[1:])))
        for invalid in (0, True, 65, 3.5):
            with self.assertRaises(ValueError):
                ancestry(invalid)

    def test_growth_and_reservations(self):
        for binary, counts in ((True, [1, 2, 4, 8, 16, 32]), (False, [1, 3, 6, 8, 16, 32])):
            s = schedule(binary)
            self.assertEqual([r["lanes"] for r in s["generations"]], counts)
            self.assertEqual(s["new_reusable_lanes"], 31)
            self.assertEqual(s["new_dedicated_lanes"], sum(counts)-1)
            self.assertEqual(s["build_slots"], 126)
            self.assertAlmostEqual(s["allocated_kg"], 100+125*97.7)
            self.assertAlmostEqual(s["allocated_kwh"], 19933.46+125*18893.46)
            self.assertAlmostEqual(s["max_kg_per_added_lane"], 2.3)
            for field, limit in (("prior_free_kg", "max_kg_per_added_lane"),
                                 ("prior_free_kwh", "max_kwh_per_added_lane")):
                rows = s["generations"][1:]
                self.assertTrue(all(r["new_lanes_total"]*s[limit] <= r[field]+1e-8 for r in rows))
                self.assertTrue(any(r["new_lanes_total"]*(s[limit]+.001) > r[field] for r in rows))

    def test_capacity(self):
        for binary in (True, False):
            t = schedule(binary)["target_floor"]
            self.assertEqual(t["builds"], 101)
            self.assertEqual(t["one_lane_build_limit"], 13)
            self.assertEqual(t["one_lane_terminal_ceiling"], 5)
            self.assertEqual(t["one_supply_build_limit"], 19)
            self.assertEqual(t["one_supply_terminal_ceiling"], 8)
            self.assertAlmostEqual(t["build_kwh"], 1904704.46)
            self.assertGreater(t["terminal_mean_kw"], 390)
            self.assertEqual(t["max_g6_from_one_supply_without_storage"], 3 if binary else 2)

    def test_material_conservation(self):
        for stock in (0, 100, 600, 1000):
            for y in (.5, .9, 1.):
                m = material(400, 2, 100, stock, y)
                self.assertEqual(m["demand_kg"], 600)
                self.assertAlmostEqual(stock+m["extracted_kg"],
                                       m["demand_kg"]+m["unused_kg"]+m["waste_kg"])
                self.assertAlmostEqual(m["extracted_kg"]*y, max(0., 600-stock))
        for args in ((1, -1, 2, 0, 1), (1, 1, 2, 0, 0), (1, 2, 1, 0, 1.1),
                     (1, 1, 1, float("inf"), .5)):
            with self.assertRaises(ValueError):
                material(*args)

    def test_saved(self):
        compare(report(), json.loads(RESULT.read_text()))
