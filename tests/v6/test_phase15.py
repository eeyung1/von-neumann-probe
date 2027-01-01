"""Phase 15 parity, scheduling, budgets and independent statistical checks."""
from dataclasses import replace
from itertools import product
import json
import unittest

import numpy as np

from research.v6.phase10.audit.polytope import DESIGN, OUTAGES
from research.v6.phase10.screen import lower_bound
from simulator.v6.adaptive import budget
from simulator.v6.logistics import Case
from simulator.v6.phase8.emergency import MODES, provision
from simulator.v6.phase11.study import inputs_for, draws
from simulator.v6.phase13.control import BUDGET
from simulator.v6.phase14.engine import evaluate, path, startups
from simulator.v6.phase15.engine import (
    ARM, PLAN, check_budget, dispatch, downstream, flexible, matched, route)
from simulator.v6.phase15.study import RESULTS, ROUTES, TIMES, files, weights


class Recovery(unittest.TestCase):
    def test_partition(self):
        for f, r in product((0, .001, .4, 1), (0, .9, 1)):
            masses = [0., 0.]
            for events in product((0, 1), repeat=5):
                k = sum(events)
                if k < 2:
                    masses[k] += f**k*(1-f)**(5-k)*(r if k else 1)
            np.testing.assert_allclose(weights(f, r), masses)
            self.assertLessEqual(sum(masses), 1+1e-12)
        for args in ((-.1, 1), (1, 1.01)):
            with self.assertRaises(ValueError):
                weights(*args)

    def test_founder_ceiling(self):
        self.assertEqual(BUDGET, 66540)
        self.assertEqual(ARM.cost, 2000)
        self.assertEqual(PLAN["restart_wh"], 500)
        for h in (1, 20):
            check_budget(h)
        for h in (0, .01, 21):
            with self.assertRaises(ValueError):
                check_budget(h)
        self.assertEqual((BUDGET-500)//ARM.cost, 33)

    def test_transfer_envelopes(self):
        d = budget(provision(2)[0], False)[0]
        case = Case(1., 2.7, 1., 2.5)
        for name, kwh in (("original", 20120.96), ("fast_return", 19999.46), ("both", 19989.335)):
            carrier = route(case, name, 6)
            self.assertAlmostEqual(carrier.ledger(d)["kg"], 99.455)
            self.assertAlmostEqual(carrier.ledger(d)["kwh"], kwh)
            self.assertEqual(carrier.fits(d), name != "original")
            self.assertEqual(carrier.flight, 40.5)
        self.assertFalse(replace(carrier, return_kw=0).fits(d))
        self.assertFalse(replace(carrier, duration=.5).fits(d))
        for g in (3, 6):
            self.assertEqual(route(case, "g3", g).fits(d), g == 3)
            self.assertEqual(route(case, "g6", g).fits(d), g == 6)

    def test_carrier_queue_and_return(self):
        d = budget(provision(2)[0], False)[0]
        case = Case(1., 2.7, 1., 2.5)
        ready = np.array([[False, True, True, True, True, True]]*2)
        args = ready, np.zeros((2, 8)), np.array([0., 20.])
        _, _, _, denied = dispatch(d, route(case, "original", 3), *args)
        np.testing.assert_array_equal(denied, 0)
        owners, live, lag, moved = dispatch(d, route(case, "both", 3), *args)
        # Second arrival at 135.675 h or 155.675 h, limit 155.346... h.
        np.testing.assert_array_equal(moved, [2, 1])
        self.assertEqual(owners[0, 0], 2)
        self.assertEqual(owners[0, 6], 3)
        self.assertFalse(live[1, 6])
        self.assertAlmostEqual(lag[0, 6], 135.675-(d.window-d.hours))
        self.assertAlmostEqual(lag[1, 0]-lag[0, 0], 20.)

    def test_terminal_downtime(self):
        d = budget(provision(2)[0], False)[0]
        ready = np.ones((2, 32), bool)
        carrier = route(Case(1., 2.7, 1., 2.5), "both", 6)
        _, active, _, moved = downstream(
            d, 5, ready, np.zeros((2, 32)), np.full((2, 1), d.hours),
            np.ones((2, 3), bool), np.zeros((2, 3)), carrier, np.array([0, 20]), "two")
        self.assertEqual(active[0].sum(), 61)
        # Nine two-station waves fit after the reset. Two of the 18
        # second shifts need reassignment from the omitted terminal slots.
        self.assertEqual(moved[1], 2)
        self.assertEqual(active[1].sum(), 32+18)

    def test_phase14_paths_and_subset(self):
        for i, s in enumerate(OUTAGES):
            n = 600
            inputs, case = inputs_for(61500, s, i, n)
            events = draws(61500, i, n)
            uniforms = np.random.default_rng([61500, i, 14]).random((2, n, 2))
            starts = startups(ARM, uniforms)
            boundary = np.arange(n)%5+1
            first, old, spent = path(False, inputs, case, ARM, events, starts)
            other, new, energy, _ = flexible(inputs, case, events, starts, "original", boundary, 0)
            np.testing.assert_array_equal(first, other)
            np.testing.assert_array_equal(energy, spent)
            for m in MODES:
                np.testing.assert_array_equal(old[m], new[m])
            prior, _ = evaluate(inputs, case, ARM, events, uniforms)
            _, binary, b = path(True, inputs, case, ARM, events, starts)
            for name, h, x, _, peak in matched(inputs, case, events, uniforms, boundary, ROUTES[s]):
                _, full, c, _ = flexible(inputs, case, events, starts, name, boundary, h)
                choose = first.all(axis=1)
                for m in MODES:
                    np.testing.assert_array_equal(x[m], np.where(choose, binary[m], full[m]))
                    if name == "original" and h == 0:
                        np.testing.assert_array_equal(x[m], prior[m])
                self.assertEqual(peak, int(np.where(choose, b, c).max())+(500 if h else 0))


class Audit(unittest.TestCase):
    def test_evidence(self):
        data = json.loads(RESULTS.read_text())
        self.assertEqual(data["plan"], PLAN)
        self.assertEqual(data["files"], files())
        self.assertEqual(PLAN["shock_per_boundary"], .001)
        self.assertEqual(set(data["results"]), set(OUTAGES))
        for s, routes in data["results"].items():
            self.assertEqual(set(routes), set(ROUTES[s]))
            for name, row in routes.items():
                self.assertEqual(set(row["strata"]), set(map(str, TIMES)))
                for h, cell in row["strata"].items():
                    base = routes["original"]["strata"][h]
                    self.assertLessEqual(cell["peak_wh"], BUDGET)
                    self.assertEqual((cell["peak_wh"]-(500 if int(h) else 0)) % ARM.cost, 0)
                    self.assertEqual(set(cell["counts"]), set(MODES))
                    if s == "expensive" and name in ("original", "g6"):
                        self.assertEqual(cell["moves"]["g3"], 0)
                    for m, k in cell["counts"].items():
                        w, l = cell["wins"][m], cell["losses"][m]
                        self.assertTrue(0 <= w <= k <= PLAN["n"]-l and l >= 0)
                        self.assertEqual(k-base["counts"][m], w-l)
                        if s == "expensive" and name in ("original", "g3"):
                            self.assertEqual(cell["moves"][m], 0)

    def test_independent_bounds_and_breakpoints(self):
        from research.v6.phase15.audit import audit
        report = audit(json.loads(RESULTS.read_text()))
        self.assertAlmostEqual(report["expensive"]["original"]["1"], .949734, places=5)
        self.assertEqual(report["expensive"]["both"]["1"], 0.)
        self.assertAlmostEqual(report["degraded"]["original"]["1"], .786843, places=5)
