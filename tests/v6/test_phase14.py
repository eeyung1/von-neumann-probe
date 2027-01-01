"""Check the reserve transition, analytical factor and all published estimates."""
from dataclasses import replace
import json
import unittest

import numpy as np
from scipy.stats import beta

from research.v6.phase10.audit.polytope import DESIGN, OUTAGES
from research.v6.phase10.screen import lower_bound
from simulator.v6.phase11.study import inputs_for
from simulator.v6.phase11.workshops import draws
from simulator.v6.phase13.control import BUDGET, Controller
from simulator.v6.phase13.engine import evaluate as previous
from simulator.v6.phase14.engine import commission, evaluate, startups
from simulator.v6.phase14.study import ARMS, MODES, PLAN, RESULTS, files


class Startup(unittest.TestCase):
    def test_probabilities_and_funding(self):
        for patch in (dict(reserve_success=-.1), dict(reserve_late=1.1),
                      dict(cost=16636), dict(cost=0), dict(success=1.1)):
            with self.assertRaises(ValueError):
                replace(ARMS["baseline"], **patch).policy()

    def test_delay_requires_success(self):
        arm = replace(ARMS["baseline"], reserve_success=.5, reserve_late=.5)
        u = np.array([[[.1, .6], [.1, .2], [.8, .8]],
                      [[.7, .2], [.3, .2], [.1, .1]]])
        ok, late = startups(arm, u)
        np.testing.assert_array_equal(ok, [1, 2, 0])
        np.testing.assert_array_equal(late, [0, 2, 0])

    def test_charges_and_maturity(self):
        arm = ARMS["durable"]
        fleet = Controller(arm.policy(), 3, arm.cost, 0)
        events = draws(61400, 1, 3)
        live = np.zeros((3, 2), bool)
        lag = np.zeros_like(live, float)
        starts = np.array([0, 1, 2]), np.array([0, 1, 1])
        for g in range(3):
            commission(fleet, True, g, live, lag, events[g], starts)
            np.testing.assert_array_equal(fleet.active, [1, 1, 2] if g == 0 else [1, 2, 3])
            np.testing.assert_array_equal(fleet.pending, [0, 1, 1] if g == 0 else [0, 0, 0])
            np.testing.assert_array_equal(fleet.balance, BUDGET-8000)
            np.testing.assert_array_equal(fleet.spare, 0)

    def test_fatal_factor_and_phase13_parity(self):
        arm = ARMS["baseline"]
        for i, label in enumerate(OUTAGES):
            n = 250
            inputs, case = inputs_for(61400, label, i, n)
            events = draws(61400, i, n)
            uniforms = np.random.default_rng([61400, i, 14]).random((2, n, 2))
            joint, spent = evaluate(inputs, case, arm, events, uniforms)
            for fatal in (0., .1, 1.):
                ref, _, totals = previous(inputs, case, replace(arm.policy(), fatal=fatal),
                                          events, arm.cost, probe=(0, "both"))
                survived = np.all([e.blackout >= fatal for e in events], axis=0)
                for m in MODES:
                    np.testing.assert_array_equal(joint[m] & survived, ref[m])
                if fatal == 0.:
                    np.testing.assert_array_equal(spent, totals["spent_wh"])

    def test_perfect_immediate_equals_control(self):
        arm = ARMS["perfect_starts"]
        inputs, case = inputs_for(61400, "expensive", 3, 500)
        events = draws(61400, 3, 500)
        x, spent = evaluate(inputs, case, arm, events, np.zeros((2, 500, 2)))
        y, _, totals = previous(inputs, case, arm.policy(), events, arm.cost, probe=(0, "both"))
        for m in MODES:
            np.testing.assert_array_equal(x[m], y[m])
        np.testing.assert_array_equal(spent, totals["spent_wh"])


class Audit(unittest.TestCase):
    def test_phase14(self):
        data = json.loads(RESULTS.read_text())
        self.assertEqual(data["plan"], PLAN)
        self.assertEqual(data["files"], files())
        self.assertEqual(set(data["results"]), set(ARMS))
        alpha = .05/(2*9*5*4)
        self.assertEqual(data["tail"], alpha)
        self.assertEqual(PLAN["fatal_per_boundary"], .001)
        for key, cases in data["results"].items():
            self.assertEqual(set(cases), set(OUTAGES))
            for label, row in cases.items():
                self.assertTrue(4*ARMS[key].cost <= row["peak_wh"] <= BUDGET)
                self.assertEqual(row["peak_wh"] % ARMS[key].cost, 0)
                self.assertEqual(set(row["counts"]), set(MODES))
                values = {k: {} for k in ("rate", "lower", "upper")}
                n = PLAN["n"]
                for m, k in row["counts"].items():
                    self.assertTrue(0 <= k <= n)
                    values["rate"][m] = k/n
                    values["lower"][m] = beta.ppf(alpha, k, n-k+1) if k else 0.
                    values["upper"][m] = beta.isf(alpha, k+1, n-k) if k < n else 1.
                for field, estimates in values.items():
                    v = lower_bound(OUTAGES[label], estimates, *DESIGN)
                    self.assertAlmostEqual(row["conditional"][field], v, places=10)
                    self.assertAlmostEqual(row["joint"][field], v*.999**5, places=10)
                q = row["joint"]
                status = ("pass" if q["lower"] >= .95 else "below" if q["upper"] < .95
                          else "inconclusive")
                self.assertEqual(q["status"], status)

    def test_followup_and_inversion(self):
        from hashlib import sha256
        from pathlib import Path
        from research.v6.phase14 import target
        data = json.loads(target.OUTPUT.read_text())
        self.assertEqual(data["protocol"], target.TARGET)
        self.assertEqual(data["files"], {p.name: sha256(p.read_bytes()).hexdigest() for p in
                                        (Path(target.__file__), target.PROTOCOL, RESULTS)})
        self.assertIsNone(target.fatal_limit(.94999))
        self.assertEqual(target.fatal_limit(.95), 0.)
        self.assertEqual(data["tail"], .05/40)
        self.assertLessEqual(data["peak_wh"], BUDGET)
        self.assertEqual(set(data["results"]), set(OUTAGES))
        self.assertEqual(target.TARGET["arm"], "both_instant")
        self.assertNotEqual(target.TARGET["seed"], PLAN["seed"])
        self.assertEqual(target.TARGET["n"], 500000)
        self.assertEqual(target.TARGET["fatal_per_boundary"], .001)
        a = ARMS[target.TARGET["arm"]]
        self.assertEqual((a.success, a.reserve_success, a.retain, a.cost, a.late, a.reserve_late),
                         (.995, .995, .99, 2000, 0., 0.))
        for s, row in data["results"].items():
            self.assertEqual(set(row["counts"]), set(MODES))
            n = target.TARGET["n"]
            for field in ("rate", "lower", "upper"):
                x = {}
                for m, k in row["counts"].items():
                    self.assertTrue(0 < k < n)
                    x[m] = dict(rate=k/n, lower=beta.ppf(.05/40, k, n-k+1),
                                upper=beta.isf(.05/40, k+1, n-k))[field]
                q = lower_bound(OUTAGES[s], x, *DESIGN)
                self.assertAlmostEqual(q, row["conditional"][field], places=10)
                self.assertAlmostEqual(q*.999**5, row["joint"][field], places=10)
                f = row["fatal_limit"][field]
                if q < .95:
                    self.assertIsNone(f)
                else:
                    self.assertTrue(0 <= f <= 1)
                    self.assertAlmostEqual(q*(1-f)**5, .95, places=10)
            self.assertEqual(target.report(row["counts"], s), row)
