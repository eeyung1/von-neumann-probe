import unittest
from collections import Counter

from simulator.v5 import anchors, paired, reserve_cost as rc
from simulator.v5.mission import Mission


class CostTests(unittest.TestCase):
    def test_equal_effort_across_sources(self):
        for source, cost in rc.GRID:
            values = rc.adjusted(source, cost)
            self.assertAlmostEqual(anchors.reserved_effort(values+rc.BASE[6:]) + cost,
                                   rc.BUDGET, 10)
            for slot, y in enumerate(values, 1):
                if slot not in rc.SOURCES[source]:
                    self.assertEqual(y, rc.BASE[slot-1])
        for invalid in (-1, 10, float("nan")):
            with self.assertRaises(ValueError):
                rc.adjusted("G1", invalid)

    def test_roots_and_monotonicity(self):
        for s in rc.SOURCES:
            self.assertEqual(rc.threshold(s, recovery=0), 0)
            c = rc.threshold(s)
            self.assertAlmostEqual(rc.advantage(s, c), 0, 12)
            self.assertGreater(rc.advantage(s, c-.001), 0)
            self.assertLess(rc.advantage(s, c+.001), 0)
        self.assertLess(rc.threshold("G1"), rc.threshold("G1+G2"))
        self.assertLess(rc.threshold("G1+G2"), rc.threshold("G2"))

    def test_added_failures_use_the_correct_indexed_repair_draw(self):
        # A direct reconstruction that avoids pattern compression and
        # rechecks the new repair actions in the full event engine.
        size = 1200
        groups = rc.group((0, size))
        hist = rc.outcomes(groups, "C")
        for j in (0, 3, 7, 10):
            independent = Counter()
            for i in range(size):
                raw = paired.draw_words(i)
                cut = rc.CUTS[j] + paired.THRESHOLDS[2][6:]
                stop = next((g for g in range(1, 7) if raw[251+g] < paired.OUTAGE), 7)
                failures = tuple(s for s in range(1, (1 << stop) - 1) if raw[s-1] < cut[s-1])
                faults = tuple(s for s in range(1, (1 << stop) - 1) if raw[125+s] < paired.FAULT)
                repair = sum(1 << s for s in (3,4,5,6) if raw[255+s] < paired.RECOVER)
                pattern = ((failures,)*3, faults, stop, repair)
                a = paired.evaluate(paired.draw(i), "P2", "C")
                b = paired.evaluate(pattern, "P6", "C")
                independent[a, b] += 1
                if failures and failures[0] in (3,4,5,6):
                    result = Mission("P6", "C", paired.case_for(pattern, "P6"), False).run()
                    self.assertEqual((b.K, b.J), (result["K"], result["J"]))
            self.assertEqual(hist[j], independent)

    def test_short_run_is_explicit(self):
        result = rc.report(100, 1)
        self.assertFalse(result["complete"])
        self.assertEqual(len(result["comparisons"]), 33)
        for row in result["comparisons"]:
            self.assertEqual(row["ties"] + row["wins"] + row["losses"], 100)
