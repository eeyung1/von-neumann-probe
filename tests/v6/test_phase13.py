"""Independent controls, energy conservation and held-out interval checks."""
from collections import Counter
import json
import unittest

import numpy as np
from scipy.stats import beta

from research.v6.phase10.screen import lower_bound
from simulator.v6.phase11.mission import simulate
from simulator.v6.phase13.control import ACTIONS, BUDGET, MULT, Controller, orders
from simulator.v6.phase13.study import (
    MODES, OUTAGES, PLAN, RESULTS, RULES, Policy, draws, evaluate, files, inputs_for, select)
from research.v6.phase10.audit.polytope import DESIGN


class Activation(unittest.TestCase):
    def test_integer_feasibility(self):
        self.assertEqual(BUDGET, 66540)
        pairs, spare, funds = np.indices((33, 3, 34)).reshape(3, -1)
        for action in ACTIONS:
            n, s = orders(action, pairs, spare, funds)
            self.assertTrue(np.all((n >= 0) & (n <= pairs)))
            self.assertTrue(np.all((s >= 0) & (s <= spare)))
            self.assertTrue(np.all(n+MULT*s <= funds))
        with self.assertRaises(ValueError):
            orders("borrow", pairs, spare, funds)
        for price, count in ((-1, 0), (100, 3), (17000, 2), (1.5, 1)):
            with self.assertRaises(ValueError):
                Controller(Policy(1), 1, price, count)

    def test_half_bank_then_activate(self):
        fleet = Controller(Policy(1), 1, 2000, 0)
        e = draws(61300, 0, 1)
        live = np.ones((1, 6), bool)
        lag = np.zeros_like(live, float)
        fleet.step(True, 0, live, lag, e[0], {}, "half")
        self.assertEqual((fleet.attempts[0], fleet.credit[0], fleet.active[0]), (2, 2, 3))
        fleet.step(True, 1, ~live, lag, e[1], {}, "both")
        self.assertEqual((fleet.attempts[0], fleet.credit[0], fleet.active[0]), (3, 0, 6))
        self.assertEqual(fleet.spare[0], 0)
        self.assertEqual(fleet.balance[0], BUDGET-14000)

    def test_lag_and_shared_loss(self):
        fleet = Controller(Policy(1, fatal=.5), 1, 2000, 0)
        e = draws(61300, 1, 1)
        e[0].blackout[:] = .9
        e[1].blackout[:] = 0.
        live = np.ones((1, 2), bool)
        lag = np.array([[0., 1.]])
        fleet.step(True, 0, live, lag, e[0], {})
        self.assertEqual((fleet.attempts[0], fleet.deferred[0], fleet.credit[0]), (0, 1, 1))
        fleet.step(True, 1, ~live, lag, e[1], {}, "one")
        self.assertEqual(fleet.active[0], 0)
        self.assertEqual((fleet.paid[0], fleet.attempts[0]), (1, 0))
        self.assertEqual(fleet.balance[0], BUDGET-6000)
        fleet.step(True, 2, live, lag, e[2], {}, "one")
        self.assertEqual(fleet.active[0], 0)
        self.assertEqual((fleet.paid[0], fleet.attempts[0]), (1, 0))
        self.assertEqual(fleet.balance[0], BUDGET-6000)

    def test_charge_failure_and_no_future_draws(self):
        fleet = Controller(Policy(1, success=.5), 2, 2300, 1)
        e = draws(61300, 0, 2)[0]
        e.commissioning[0] = 0.
        e.commissioning[1] = .9
        live = np.ones((2, 2), bool)
        keys = fleet.step(True, 0, live, np.zeros_like(live), e, {})
        self.assertEqual(keys[0], keys[1])
        np.testing.assert_array_equal(fleet.active, [3, 2])
        np.testing.assert_array_equal(fleet.balance, [BUDGET-6900]*2)

    def test_table_reserve_exhaustion_and_no_refill(self):
        e = draws(61300, 7, 1)
        live = np.ones((1, 2), bool)
        lag = np.zeros_like(live, float)
        seed = Controller(Policy(1), 1, 13000, 0)
        key = seed.step(True, 0, live, lag, e[0], {})
        fleet = Controller(Policy(1), 1, 13000, 0)
        fleet.step(True, 0, live, lag, e[0], {"both": [int(key[0])]})
        self.assertEqual((fleet.active[0], fleet.spare[0], fleet.balance[0]), (4, 0, 1540))
        fleet.step(True, 1, live, lag, e[1], {}, "both")
        self.assertEqual((fleet.active[0], fleet.spare[0], fleet.balance[0]), (4, 0, 1540))
        self.assertEqual(fleet.credit[0], 2)

    def test_ties_sparse_and_improvement(self):
        hist = {k: Counter(n=n) for k, n in [(1, 30), (2, 29), (3, 30)]}
        for key in (2, 3):
            for mode in MODES:
                hist[key]["half", mode] = 20
        self.assertEqual(select(hist, .4), {"half": [3]})

    def test_unconstrained_phase11_parity(self):
        for i, label in enumerate(OUTAGES):
            inputs, case = inputs_for(61300, label, i, 120)
            events = draws(61300, i, 120)
            p = Policy(**PLAN["profiles"]["combined"])
            for prepaid in (0, 1, 2):
                equivalent = Policy(**dict(vars(p), initial=1+prepaid))
                old, metrics = simulate(inputs, case, equivalent, events)
                new, _, stats = evaluate(inputs, case, p, events, 1000, prepaid)
                for mode in MODES:
                    np.testing.assert_array_equal(new[mode], old[mode]["joint"])
                np.testing.assert_array_equal(stats["attempts"]-stats["interrupted"], metrics["attempts"])


class Audit(unittest.TestCase):
    def test_paired(self):
        from research.v6.phase13.paired import paired
        data = json.loads(RESULTS.read_text())
        report = paired(data)
        self.assertEqual(report, json.loads(RESULTS.with_name("paired.json").read_text()))
        self.assertAlmostEqual(report["tail"], .05/320)
        for group in report["comparisons"].values():
            for comparison in group.values():
                self.assertLessEqual(comparison["lower"], comparison["gain"])
                self.assertLessEqual(comparison["gain"], comparison["upper"])

    def test_pilot(self):
        data = json.loads(RESULTS.read_text())
        self.assertEqual(data["plan"], PLAN)
        self.assertEqual(data["files"], files())
        n = PLAN["test_n"]
        alpha = .05/(2*4*5*6*4)
        self.assertEqual(data["tail"], alpha)
        self.assertEqual(set(data["results"]), {f"{k}_{c}" for k in PLAN["profiles"]
                                                for c in PLAN["costs_wh"]})
        for key, scenarios in data["results"].items():
            cost = int(key.split("_")[-1])
            self.assertEqual(set(scenarios), set(OUTAGES))
            for label, row in scenarios.items():
                self.assertEqual(len(row["actions"]), 5)
                self.assertEqual(set(row["rules"]), set(RULES))
                ref = row["rules"]["eager"]["counts"]
                for rule in row["rules"].values():
                    t = rule["totals"]
                    self.assertLessEqual(t["peak_wh"], BUDGET)
                    self.assertLessEqual(t["spent_wh"], n*t["peak_wh"])
                    self.assertEqual(t["spent_wh"], cost*(t["attempts"]+2*t["reserves"]))
                    self.assertLessEqual(t["reserves"], 2*n)
                    self.assertTrue(0 <= t["interrupted"] <= t["attempts"])
                    values = {f: {} for f in ("rate", "lower", "upper")}
                    for mode in MODES:
                        v = rule["counts"][mode]
                        k = v["ok"]
                        self.assertEqual(k-ref[mode]["ok"], v["wins"]-v["losses"])
                        values["rate"][mode] = k/n
                        values["lower"][mode] = beta.ppf(alpha, k, n-k+1) if k else 0.
                        values["upper"][mode] = beta.isf(alpha, k+1, n-k) if k < n else 1.
                    result = rule["mission"]
                    for f, x in values.items():
                        self.assertAlmostEqual(result[f], lower_bound(OUTAGES[label], x, *DESIGN), places=10)
                    status = ("pass" if result["lower"] >= .95 else
                              "below" if result["upper"] < .95 else "inconclusive")
                    self.assertEqual(result["status"], status)

    def test_fixed_reserve_crossover(self):
        from research.v6.phase13.crossover import OUTPUT, UNITS, summary
        data = json.loads(OUTPUT.read_text())
        self.assertEqual(data["tail"], .05/480)
        self.assertEqual(set(data["results"]), {str(k) for k in range(28, 34)})
        for units in UNITS:
            cases = data["results"][str(units)]
            self.assertEqual(set(cases), set(OUTAGES))
            for label, row in cases.items():
                cells = row["counts"]
                self.assertEqual(set(cells), set(MODES))
                for c in cells.values():
                    self.assertTrue(0 <= c["losses"] <= c["one"] <= PLAN["test_n"]-c["wins"])
                    self.assertTrue(0 <= c["wins"] <= c["both"] <= PLAN["test_n"]-c["losses"])
                self.assertEqual(row, dict(counts=cells, **summary(cells, label)))
                delta = row["both"]-row["one"]
                self.assertLessEqual(row["lower"], delta)
                self.assertLessEqual(delta, row["upper"])
                self.assertEqual(delta > 0, units >= 30)
