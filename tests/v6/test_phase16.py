import json
import unittest

import numpy as np
from scipy.stats import beta

from research.v6.phase10.audit.polytope import OUTAGES, DESIGN
from research.v6.phase10.screen import lower_bound
from simulator.v6.phase11.study import inputs_for, draws
from simulator.v6.phase14.engine import path as original, startups
from simulator.v6.phase16.study import ARM, MODES, PLAN, RESULTS, Repair, path


class EarlyRestore(unittest.TestCase):
    def test_delay_and_no_repeat(self):
        fleet = Repair(2, "founder", np.array([.919, .92]))
        events = draws(61600, 0, 2)
        empty = np.zeros((2, 2), bool)
        starts = np.full(2, 2), np.zeros(2, int)
        for g, expected in enumerate(([2, 2], [1, 0], [1, 0])):
            events[g].retention[:] = 1 if g < 2 else 0
            fleet.transition(True, g, empty, empty.astype(float), events[g], starts)
            np.testing.assert_array_equal(fleet.active, expected)
            np.testing.assert_array_equal(fleet.balance, 66540-8000-4000)
        np.testing.assert_array_equal(fleet.restored, [True, False])

    def test_late_retirement_and_module_charge(self):
        fleet = Repair(2, "modules", np.zeros(2))
        events = draws(61600, 1, 2)
        empty = np.zeros((2, 2), bool)
        for g in range(4):
            events[g].retention[:] = 0.
            if g in (1, 2):
                events[g].retention[g-1, 0] = 1.
            fleet.transition(True, g, empty, empty.astype(float), events[g], (np.full(2, 2), np.zeros(2, int)))
        np.testing.assert_array_equal(fleet.attempted, [True, False])
        np.testing.assert_array_equal(fleet.active, [3, 2])
        np.testing.assert_array_equal(fleet.balance, 58540)

    def test_control(self):
        n = 160
        inputs, case = inputs_for(61600, "expensive", 0, n)
        events = draws(61600, 0, n)
        starts = startups(ARM, np.random.default_rng(61600).random((2, n, 2)))
        for b in (True, False):
            _, control, (_, _, wh) = path(b, inputs, case, events, starts, "control", np.zeros(n))
            _, old, original_wh = original(b, inputs, case, ARM, events, starts)
            for m in MODES:
                np.testing.assert_array_equal(control[m], old[m])
            np.testing.assert_array_equal(wh, original_wh)

    def test_archive(self):
        data = json.loads(RESULTS.read_text())
        self.assertEqual(data["plan"], PLAN)
        self.assertEqual(data["module_peak_kwh"], 262.)
        self.assertEqual(data["tail"], .05/160)
        self.assertEqual(set(data["results"]), set(OUTAGES))
        n = PLAN["n"]
        for s, rows in data["results"].items():
            self.assertEqual(set(rows), set(PLAN["rules"]))
            for key, row in rows.items():
                self.assertTrue(0 <= row["restored"] <= row["attempts"] <= n)
                self.assertLessEqual(row["peak_wh"], 66540)
                self.assertEqual(set(row["counts"]), set(MODES))
                x, caps = {}, []
                for m, c in row["counts"].items():
                    self.assertEqual(c["ok"]-rows["control"]["counts"][m]["ok"], c["wins"]-c["losses"])
                    self.assertLessEqual(c["wins"]+c["losses"], row["attempts"])
                    x[m] = beta.ppf(.05/160, c["ok"], n-c["ok"]+1)
                    caps.append(beta.isf(.05/60, c["wins"]+1, n-c["wins"]))
                self.assertAlmostEqual(row["gain_cap"], max(caps), places=10)
                self.assertAlmostEqual(row["joint"]["lower"], .999**5*lower_bound(OUTAGES[s], x, *DESIGN), places=10)
