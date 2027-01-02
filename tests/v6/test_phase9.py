"""Boundary cases and cross-checks on non-confirmation draws."""
import json
import unittest
from unittest.mock import patch

from research.v6.phase9.audit import minimum
from simulator.v6.phase8.study import PLAN8, block as parent_block, outage, RESULTS as PREVIOUS
from simulator.v6.phase9.power import lines, penalties, report, tolerance, worst
from simulator.v6.phase9.study import LOCK, PLAN9, block, freeze


class PowerTests(unittest.TestCase):
    def test_lock(self):
        self.assertEqual(freeze(), json.loads(LOCK.read_text()))
        with patch.dict(PLAN9, stress_seed=PLAN8["stress_seed"]), self.assertRaises(ValueError):
            freeze()

    def test_same_dispatch_as_phase8(self):
        with patch.dict(PLAN8, stress_seed=900):
            for key in ("nominal", "degraded", "expensive"):
                old = parent_block(("stress", key, 0, 275, dict(modules=2)))[1]
                new = block((900, key, 0, 275))[1]
                self.assertEqual(new, {mode: k for (_, mode, on), k in old.items() if on})

    def test_baseline_with_old_counts(self):
        for name, row in json.loads(PREVIOUS.read_text())["scenarios"].items():
            cells = {k: v["on"] for k, v in row["conditional"].items()}
            base = report(cells, outage(name), PLAN9)["baseline"]
            for field in ("rate", "lower", "upper"):
                self.assertAlmostEqual(base[field], row["worst"][field]["value"])
            self.assertEqual(base["status"], row["stress_status"])

    def test_joint_table(self):
        x = dict(two=.993, mixed=.97, one=.55, island=.90)
        for p in (0., .15, .4):
            rows = lines(p, x)
            for w in (0., .02, .4, .72, 1.):
                self.assertAlmostEqual(worst(rows, w), minimum(p, x, w))

    def test_total_loss_even_with_perfect_workshops(self):
        x = dict(two=1., one=1., mixed=1., island=1.)
        rows = lines(.4, x)
        self.assertAlmostEqual(worst(rows), 1-.02*(1-.95*.98**2))
        self.assertAlmostEqual(worst(rows, 1), .98)
        self.assertAlmostEqual(worst(lines(0., x), 1), 1.)
        self.assertEqual(worst(rows, blackout=1.), 0.)
        with self.assertRaises(ValueError):
            worst(rows, .1, .2)

    def test_limits_include_all_vertices(self):
        rows = [dict(independent=.97, loss=.04), dict(independent=.96, loss=.001)]
        self.assertAlmostEqual(tolerance(rows, .95), .5)
        self.assertIsNone(tolerance(rows, .961))
        self.assertEqual(tolerance(rows, .90), 1.)
        self.assertEqual(tolerance(rows, .96), 0.)

    def test_assumption_guards(self):
        with self.assertRaises(ValueError):
            lines(.01, {})
        with self.assertRaises(ValueError):
            penalties(dict(one=.8, mixed=.6, island=.9))
        with self.assertRaises(ValueError):
            penalties(dict(one=.1, mixed=.9, island=.3))
