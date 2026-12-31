import math
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from simulator.v5 import estimates, paired
from simulator.v5.mission import Mission


class EstimatesTests(unittest.TestCase):
    def test_binomial_limits(self):
        for k in (1, 5, 13, 19, 20):
            p = estimates.lower(k, 20, .01)
            self.assertAlmostEqual(sum(math.comb(20, i)*p**i*(1-p)**(20-i)
                                       for i in range(k, 21)), .01, places=11)
        self.assertEqual(estimates.lower(0, 1, .01), 0)
        self.assertAlmostEqual(estimates.lower(1, 1_000_000, .05),
                               1-.95**(1/1_000_000), places=12)
        self.assertLess(estimates.paired(0, 0, 10, .01)["lower_difference"], 0)

    def test_fractional_cutoff(self):
        stats = estimates.resource({1: 24, 6: 1})
        self.assertEqual(stats["worst_5_mean"], 5)


class MatchedTests(unittest.TestCase):
    def compare(self, pattern, hw, policy):
        r = Mission(policy, hw, paired.case_for(pattern, policy), trace=False).run()
        fast = paired.evaluate(pattern, policy, hw)
        for name in ("K", "B", "J", "eligible", "detected", "attempted", "completed",
                     "capacity", "mass_kg", "energy_kwh", "elapsed_h", "peak_kw"):
            self.assertEqual(getattr(fast, name), float(r[name]), (name, pattern, policy, hw))

    def test_suffix_matches_event_replay(self):
        cases = [
            ((1, 2), (), 7), ((3, 5), (), 7), ((4, 7, 15), (6, 64), 7),
            ((3, 9, 63), (3, 74), 7), ((5,), (4,), 5),
            ((1, 6), (5,), 7), ((3, 4, 5, 6), (), 6),
            (tuple(range(63, 127)), (), 7), ((7,), (16,), 4),
            (tuple(range(8, 15, 2)), (), 4),
        ]
        cases.extend(((), (), o) for o in range(1, 8))
        for j, (failed, defects, outage) in enumerate(cases):
            for recovery in [0, 120]:
                self.compare(((failed,)*3, defects, outage, recovery), "ABC"[j%3], "P6")
        for i, policy in enumerate(paired.policies.POLICY_IDS):
            self.compare(paired.draw(i), "C", policy)
            self.compare((((4,),)*3, (), 7, 120), "A", policy)

    def test_resume_and_pairing(self):
        with TemporaryDirectory() as d:
            result = paired.benchmark(200, 1, Path(d))
            self.assertEqual(result, paired.benchmark(200, 2, Path(d)))
        self.assertFalse(result["complete"])
        self.assertEqual(len(result["cells"]), 21)
        self.assertEqual(len(result["contrasts"]), 21)
        totals = {(r["hardware"], r["policy"]): r["successes"] for r in result["cells"]}
        for row in result["contrasts"]:
            a, b = row["contrast"].split("-")
            self.assertEqual(row["wins"]-row["losses"],
                             totals[row["hardware"], a]-totals[row["hardware"], b])
