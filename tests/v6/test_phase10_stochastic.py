"""Independent event sums and analytical checks of the workshop process."""
from itertools import product
import json
from math import prod, sqrt
import unittest

from benchmarks.__main__ import compare
from research.v6.phase10.workshops.accounting import schedule
from research.v6.phase10.workshops.growth import seed_requirement
from research.v6.phase10.workshops.stochastic import (
    RESULT, branching, capacity, report)


class StochasticWorkshops(unittest.TestCase):
    def test_extinction_fixed_point(self):
        for r, s, expected in ((0., 1., 0.), (1., 0., 0.), (0., 0., 1.),
                               (.6, .4, 1.), (.9, .8, 1/36), (1., .7, 0.)):
            model = branching(r, s)
            q = model["lineage_extinction"]
            self.assertAlmostEqual(q, expected)
            self.assertAlmostEqual((1-r+r*q)*(1-s+s*q), q)
            self.assertAlmostEqual(model["active_growth_factor"], r+s)
        self.assertAlmostEqual(branching(1., 1., 1.)["active_growth_factor"], (1+sqrt(5))/2)

    def test_binary_no_slack(self):
        rows = schedule(True)["generations"]
        r, s, late, fatal = .98, .97, .05, .001
        for batch in (True, False):
            actual = capacity(rows, 1, retain=r, success=s, late=late, fatal=fatal, batch=batch)
            for g, v in enumerate(actual):
                n = 2**g-1
                expected = (r*(1-late))**n*s**(g if batch else n)*(1-fatal)**g
                self.assertAlmostEqual(v, expected)
        # With one extra line and no other losses, any single miss is tolerable.
        self.assertAlmostEqual(capacity(rows, 2, success=s)[-1], s**31+31*(1-s)*s**30)

    def test_individual_histories_with_pending(self):
        # Two existing lines, one proposal at G1, two at G2.
        # Enumerate individual paths, independent of the binomial implementation.
        rows = schedule(True)["generations"][:3]
        r, s, late = .87, .81, .22
        outcomes = ((0, 1-s), (1, s*(1-late)), (2, s*late))
        expected = 0.
        for first in product((0, 1), repeat=2):
            for a, b, c in product(outcomes, repeat=3):
                active = sum(first)+(a[0] == 1)
                if active < 2:
                    continue
                for second in product((0, 1), repeat=active):
                    if sum(second)+(a[0] == 2)+(b[0] == 1)+(c[0] == 1) >= 4:
                        expected += a[1]*b[1]*c[1]*prod(r if x else 1-r for x in first+second)
        self.assertAlmostEqual(capacity(rows, 2, retain=r, success=s, late=late)[-1], expected)

    def test_deterministic_boundaries(self):
        for binary in (True, False):
            rows = schedule(binary)["generations"]
            for delay in (0, 1):
                n = seed_requirement(rows, 2, delay)["initial_lines"]
                self.assertEqual(capacity(rows, n, late=delay)[-1], 1.)
                self.assertEqual(capacity(rows, n-1, late=delay)[-1], 0.)
            self.assertEqual(capacity(rows, 32, fatal=1.)[-1], 0.)
            for invalid in (-.1, 1.01, float("nan")):
                with self.assertRaises(ValueError):
                    capacity(rows, 1, success=invalid)

    def test_thresholds(self):
        data = report()
        compare(data, json.loads(RESULT.read_text()))
        for key in ("binary", "flexible"):
            rows = schedule(key == "binary")["generations"]
            for case in data[key].values():
                n = case["minimum_initial_lines_for_95"]
                self.assertGreaterEqual(case["probability_at_minimum"], .95)
                self.assertLess(capacity(rows, n-1, **case["parameters"])[-1], .95)
                path = case["through_generation"]
                self.assertTrue(all(a+1e-14 >= b for a, b in zip(path, path[1:])))
