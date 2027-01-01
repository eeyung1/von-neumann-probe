"""Independent checks on the engineering sensitivity, without mission draws."""
from itertools import product
import json
import unittest

import numpy as np
from scipy.optimize import linprog

from benchmarks.__main__ import compare
from research.v6.phase10.isolation.check import T, lower_service
from research.v6.phase10.isolation.engineering import (
    PROPOSAL_G, RESULT, ceiling, checkpoint, mass, report)
from research.v6.phase10.verify_evidence import read


class EngineeringReview(unittest.TestCase):
    def test_two_path_mass(self):
        self.assertEqual(mass(PROPOSAL_G, PROPOSAL_G)["margin_g"], 0)
        self.assertFalse(mass(PROPOSAL_G, dict(PROPOSAL_G, contactor=12.01))["fits"])
        for bad in ({}, dict(PROPOSAL_G, contactor=0), dict(PROPOSAL_G, contactor=float("nan"))):
            with self.assertRaises(ValueError):
                mass(bad, PROPOSAL_G)

    def test_retry_timing_and_peak(self):
        base = checkpoint(0, 0, 0, 0, other_kw=5)
        self.assertTrue(base["unchanged_on_time"] and base["peak_ok"])
        r = checkpoint(5, 5, 20, 30, other_kw=5)
        self.assertEqual(r["unchanged_ready_s"], 21660)
        self.assertFalse(r["unchanged_on_time"] or r["peak_ok"])
        self.assertAlmostEqual(r["ideal_min_per_path_kw"]*359/60, 60)
        self.assertTrue(r["pack_ok"])
        self.assertTrue(checkpoint(5, 5, 20, 30, other_kw=4.9)["peak_ok"])
        self.assertFalse(checkpoint(0, 0, 0, 10000)["pack_ok"])
        for bad in (-1, float("inf"), 21600):
            with self.assertRaises(ValueError):
                checkpoint(0, bad, 0, 0)

    def test_shock_against_joint_lp(self):
        # Eight possible outcomes for path A, path B and an extra shock.
        # No independence constraints and no symmetry assumption.
        a, b, c = np.array(list(product((0, 1), repeat=3))).T
        surviving = (a+b)*(1-c)
        x = dict(two=.98, one=.7, mixed=.96, island=.94)
        costs = (np.where(surviving >= 1, x["mixed"], x["one"]),
                 np.where(surviving == 2, x["island"], 0.))
        for t in (.4, T, 1.):
            for shock in (0., .05, .96, 1.):
                service = lower_service(x, t, shock=shock)
                for idx, cost in enumerate(costs, start=1):
                    fit = linprog(cost, A_eq=[np.ones(8)], b_eq=[1.],
                                  A_ub=[-a, -b, c], b_ub=[-t, -t, shock], method="highs")
                    self.assertTrue(fit.success)
                    self.assertAlmostEqual(fit.fun, service[idx], places=11)
        with self.assertRaises(ValueError):
            lower_service(x, T, shock=1.01)

    def test_expensive_limit(self):
        cells = read("confirmation-results.json")["scenarios"]["expensive"]["conditional"]
        x = {key: entry["lower"] for key, entry in cells.items()}
        expected = .954-(.95/x["two"]-.98)/.019702
        self.assertAlmostEqual(ceiling(.4, x), expected, places=11)
        self.assertIsNone(ceiling(.4, dict.fromkeys(x, .91)))

    def test_sensitivity(self):
        saved = json.loads(RESULT.read_text())
        compare(report(), saved)
        rows = saved["conditional_common_loss"]
        self.assertEqual([sum(x["grid"][i]["status"] == "pass" for x in rows.values())
                          for i in range(5)], [5, 5, 5, 4, 3])
        self.assertEqual(rows["expensive"]["grid"][3]["status"], "inconclusive")
        self.assertEqual(rows["expensive"]["grid"][4]["status"], "below")
        self.assertFalse(saved["measured"])
