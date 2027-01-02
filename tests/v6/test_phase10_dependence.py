"""Independent checks on the shared-fault stress model and ordered pilot evidence."""
from hashlib import sha256
import json
import unittest

import numpy as np

from research.v6.phase10.audit.polytope import OUTAGES, STATES, score
from research.v6.phase10.dependence.model import (
    CASES, CELLS, D, HIGH, LAM, MODES, STARTS, T, service, solve)
from research.v6.phase10.dependence.pilot_quality import PILOT, update
from research.v6.phase10.dependence.report import RESULT, crossing, report
from research.v6.phase10.verify_evidence import read
from benchmarks.__main__ import compare


class SharedFaultTests(unittest.TestCase):
    def test_archived_surfaces(self):
        for name, row in read("confirmation-results.json")["scenarios"].items():
            for field in ("rate", "lower", "upper"):
                x = {m: row["conditional"][m][field] for m in MODES}
                self.assertAlmostEqual(solve(OUTAGES[name], [x, x], "baseline"),
                                       row["mission"][field], delta=1e-10)

    def test_marginals_and_nested_cases(self):
        rates = [dict(two=.99, one=.88, mixed=.98, island=.97),
                 dict(two=.94, one=.75, mixed=.92, island=.90)]
        x = {m: (1-HIGH)*rates[0][m]+HIGH*rates[1][m] for m in MODES}
        a, b, h = np.array(STATES).T
        A, B, H, G, K = np.array(CELLS).T
        for p in OUTAGES.values():
            values = {}
            for case in CASES:
                value, pi, y = solve(p, rates, case, witness=True)
                values[case] = value
                self.assertAlmostEqual(sum(y), 1.)
                self.assertAlmostEqual(y @ G, HIGH)
                self.assertAlmostEqual(y @ H, D)
                self.assertAlmostEqual(y @ B, p)
                self.assertLessEqual(y @ A, .02+1e-10)
                self.assertGreaterEqual(y @ (A*B)+1e-10, (y @ A)*p)
                self.assertAlmostEqual(y @ K, (1-D)*2*T)
                for i, j in ((0, 0), (0, 1), (1, 0), (1, 1)):
                    rows = (a == i) & (b == j)
                    mass = pi[rows].sum()
                    shutdown = (1-LAM)*D*mass+LAM*pi[rows & (h == 1)].sum()
                    cells = (A == i) & (B == j)
                    self.assertAlmostEqual(y[cells].sum(), mass)
                    self.assertAlmostEqual(y[cells & (H == 1)].sum(), shutdown)
                if case not in ("pair", "unrestricted"):
                    for k in range(3):
                        self.assertAlmostEqual(y[(H == 0) & (K == k)].sum(), (1-D)*STARTS[k])
                self.assertAlmostEqual(solve(p, rates, case, 0.), score(x, p))
            for child, parent in (("quality", "baseline"), ("pair", "baseline"),
                                  ("joint", "quality"), ("joint", "relocation"),
                                  ("unrestricted", "joint"), ("unrestricted", "pair")):
                self.assertLessEqual(values[child], values[parent]+1e-10)

    def test_expensive_closed_form(self):
        cells = read("confirmation-results.json")["scenarios"]["expensive"]["conditional"]
        x = {m: cells[m]["lower"] for m in MODES}
        self.assertEqual(len(set(x.values())), 1)
        # Both regular stations down but no shared emergency shutdown.
        usable = (1-LAM)*.02*(1-D)+LAM*(.02-D)
        self.assertLess(usable, (1-D)*(1-T*T))
        for f in (0., .01, .05, .1, .25, 1.):
            expected = x["island"]*(.98+(1-f)*usable*T*T)
            self.assertAlmostEqual(solve(.4, [x, x], "relocation", f), expected, delta=1e-10)
        self.assertAlmostEqual(crossing(.4, x), 1-(.95/x["island"]-.98)/(usable*T*T), delta=1e-8)

    def test_limits_and_capacity(self):
        self.assertIsNone(service(1, 1, 1))
        self.assertEqual(service(1, 1, 2), "island")
        self.assertEqual(service(1, 0, 0), "one")
        self.assertEqual(service(1, 0, 2), "mixed")
        x = dict.fromkeys(MODES, 1.)
        with self.assertRaises(ValueError):
            solve(.15, [x, x], "joint", 1.1)
        with self.assertRaises(ValueError):
            solve(.15, [x, x], "unknown")
        self.assertIsNone(crossing(.15, dict.fromkeys(MODES, .8)))

    def test_pilot_fingerprints(self):
        record = json.loads(PILOT.read_text())
        self.assertEqual(len(record["sha256"]), 400)
        self.assertEqual(len(set(record["sha256"])), 400)
        # Exact replay of floating-point inputs is a separate platform-sensitive check.
        self.assertEqual(sha256(PILOT.read_bytes()).hexdigest(),
                         "8a849196b13e9bdce306b02d9525260a8d3afd9245108c9485b2572c786d2738")
        a, b = sha256(), sha256()
        update(a, "mask", np.array([1, 0]))
        update(b, "mask", np.array([0, 1]))
        self.assertNotEqual(a.digest(), b.digest())

    def test_saved_report(self):
        compare(report(), json.loads(RESULT.read_text()))
