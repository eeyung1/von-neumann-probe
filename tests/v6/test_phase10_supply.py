"""Cross-check the central supply sensitivity independently of confirmation draws."""
import json
import unittest

import numpy as np

from benchmarks.__main__ import compare
from simulator.v6.phase8.emergency import island_queue
from research.v6.phase10.isolation.supply import (
    AVERAGE, RESULT, direct, dispatch, ledger, report)
from research.v6.phase10.verify_evidence import read


class CentralSupply(unittest.TestCase):
    def test_storage_mass(self):
        self.assertEqual(ledger(0., .5, 50.)["optimistic_total_kg"], 100.)
        self.assertEqual(ledger(0., .5, 100.)["over_cap_kg"], .05)
        self.assertEqual(ledger(40., .5, 100.)["optimistic_total_kg"], 258.75)
        self.assertEqual(ledger(40., .5, 50.)["cells_additional_total_kg"], 260.)
        for bad in (0., -1., float("inf")):
            with self.assertRaises(ValueError):
                ledger(40., bad, 50.)

    def test_queue_and_energy_balance(self):
        ready = np.ones((1, 32), dtype=bool)
        finish = island_queue(ready, np.zeros(ready.shape), np.array([2]), np.array([0]))
        np.testing.assert_array_equal(finish[0], np.repeat(6+2.5*np.arange(1, 17), 2))
        # Integrate the full two-station load in half-hour intervals.
        kw = np.r_[np.full(12, 20.), np.full(80, 10.)]
        for source in (0., AVERAGE, 440/46, 10., 16., 20., 25.):
            for buffer in (0., 40., 260.):
                d = dispatch(source, buffer)
                deficit = np.cumsum((kw-source)/2)
                self.assertAlmostEqual(d["min_pair_storage_kwh"], max(0., deficit.max()))
                self.assertAlmostEqual(d["start_shortfall_kwh"], max(0., deficit[11]-2*buffer))
                self.assertAlmostEqual(d["full_shortfall_kwh"], max(0., deficit.max()-2*buffer))
        self.assertAlmostEqual(dispatch(AVERAGE, 40.)["min_constant_kw"], 440/46)
        self.assertEqual(dispatch(AVERAGE, 0.)["min_constant_kw"], 20.)
        with self.assertRaises(ValueError):
            dispatch(-1., 40.)

    def test_direct_delivery(self):
        self.assertTrue(direct(260/300)["within_power_and_energy"])
        self.assertFalse(direct(.85)["within_power_and_energy"])
        self.assertAlmostEqual(direct(.9)["other_load_ceiling_kw"], 25-20/.9)
        for bad in (0., 1.01, float("nan")):
            with self.assertRaises(ValueError):
                direct(bad)

    def test_bounds(self):
        data = report()
        compare(data, json.loads(RESULT.read_text()))
        rows = data["scenarios"]
        passed = [k for k, v in rows.items() if v["optimistic_no_pair"]["status"] == "pass"]
        self.assertEqual(passed, ["nominal"])
        for k in rows.keys()-set(passed):
            self.assertLess(rows[k]["optimistic_no_pair"]["upper"], .95)
        conditional = read("confirmation-results.json")["scenarios"]["expensive"]["conditional"]
        lower = conditional["two"]["lower"]
        row = rows["expensive"]
        self.assertAlmostEqual(row["optimistic_no_pair"]["lower"], .98*lower)
        stress = row["powered_extra_shock_0477"]
        self.assertAlmostEqual(stress["lower"], (.98+.019702*(.954-.0477))*lower)
        self.assertLess(stress["lower"], .95)
        self.assertEqual(stress["status"], "inconclusive")
