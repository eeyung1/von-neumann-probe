"""Check commissioning decisions, causal features, paired counts and uncertainty."""
import json
import unittest

import numpy as np
from scipy.stats import beta

from research.v6.phase10.screen import lower_bound
from research.v6.phase12.paired import paired
from simulator.v6.phase11.mission import simulate
from simulator.v6.phase12.engine import Fleet, advance, evaluate, observe
from simulator.v6.phase12.study import (
    DESIGN, MODES, OUTAGES, PLAN, PROFILES, RESULTS, RULES, Policy,
    draws, files, inputs_for, veto_table)


class Decisions(unittest.TestCase):
    def test_phase11_eager_control(self):
        for i, label in enumerate(OUTAGES):
            inputs, case = inputs_for(61200, label, i, 100)
            events = draws(61200, i, 100)
            policy = list(PROFILES.values())[i]
            expected, metrics = simulate(inputs, case, policy, events)
            actual, _, held, attempts, _ = evaluate(inputs, case, policy, events)
            np.testing.assert_array_equal(metrics["attempts"], attempts)
            self.assertFalse(held.any())
            for mode in MODES:
                np.testing.assert_array_equal(actual[mode][0], expected[mode]["conforming"])
                np.testing.assert_array_equal(actual[mode][1], expected[mode]["joint"])

    def test_bank_reuse_and_pending(self):
        fleet = Fleet(Policy(2), 2)
        fleet.pending[:] = 1
        fleet.credit[:] = 1
        events = draws(61200, 3, 2)
        live = np.ones((2, 4), bool)
        lag = np.array([[0, 0, 0, 1]]*2)
        advance(fleet, live, lag, events[0], np.array([True, False]))
        np.testing.assert_array_equal(fleet.active, [3, 5])
        np.testing.assert_array_equal(fleet.credit, [4, 0])
        np.testing.assert_array_equal(fleet.deferred, [1, 1])
        advance(fleet, live, lag, events[1], np.array([False, False]))
        np.testing.assert_array_equal(fleet.active, [7, 7])
        np.testing.assert_array_equal(fleet.attempts, [4, 4])
        np.testing.assert_array_equal(fleet.credit, [0, 0])

    def test_outage_cancels_held_credits(self):
        fleet = Fleet(Policy(2, fatal=1.), 1)
        live = np.ones((1, 2), bool)
        advance(fleet, live, np.zeros_like(live), draws(61200, 4, 1)[0], np.array([True]))
        self.assertEqual(fleet.active[0], 0)
        self.assertEqual(fleet.credit[0], 0)

    def test_late_child_is_unobservable(self):
        fleet = Fleet(Policy(2), 2)
        live = np.array([[True, True], [True, False]])
        lag = np.array([[0., 1.], [0., 1.]])
        state, credits = observe(fleet, False, 2, live, lag)
        self.assertEqual(state[0], state[1])
        np.testing.assert_array_equal(credits, [1, 1])
        self.assertNotEqual(state[0], observe(fleet, True, 2, live, lag)[0][0])

    def test_threshold_and_sparse_fallback(self):
        def row(n, x):
            return dict(n=n, two=n*x, mixed=n*x, one=n*x)
        hist = {1: row(40, 50), 2: row(40, 49), 3: row(39, 48)}
        self.assertEqual(veto_table(hist, 0.), {"2": [40, 49.]})
        self.assertEqual(set(veto_table(hist, .4)), {"2"})

    def test_last_boundary_counterexample(self):
        # 13 active lines, 25 released parents, twelve proposals.
        self.assertLess(2*(13+12*.99), 50)
        self.assertGreater(.99**12, .88)
        fleet = Fleet(Policy(13, success=.99), 2)
        event = draws(61200, 9, 2)[-1]
        event.commissioning[:] = 0.
        parents = np.ones((2, 25), bool)
        advance(fleet, parents, np.zeros_like(parents), event, np.array([True, False]))
        np.testing.assert_array_equal(2*fleet.active, [26, 50])


class PilotEvidence(unittest.TestCase):
    def test_paired_advantage(self):
        data = json.loads(RESULTS.read_text())
        saved = json.loads(RESULTS.with_name("paired.json").read_text())
        values = paired(data)
        n = PLAN["test_n"]
        tail = .05/400
        for name, rows in data["profiles"].items():
            for label, row in rows.items():
                for policy in ("binary", "threshold"):
                    x = {}
                    for mode, cell in row["rules"][policy]["conditional"].items():
                        w, l = cell["wins"], cell["losses"]
                        lo = beta.ppf(tail, l, n-l+1) if l else 0.
                        hi = beta.isf(tail, w+1, n-w) if w < n else 1.
                        x[mode] = lo-hi
                    expected = lower_bound(OUTAGES[label], x, *DESIGN)
                    self.assertAlmostEqual(saved[policy][name][label], expected, places=10)
                    self.assertAlmostEqual(values[policy][name][label], expected, places=10)

    def test_controls_and_outage_linear_program(self):
        data = json.loads(RESULTS.read_text())
        self.assertEqual(data["plan"], PLAN)
        self.assertEqual(data["files"], files())
        self.assertNotEqual(PLAN["test_seed"], PLAN["train_seed"])
        self.assertEqual(set(data["profiles"]), set(PROFILES))
        alpha = .05/(2*len(MODES)*len(OUTAGES)*len(PROFILES)*len(RULES))
        self.assertEqual(alpha, data["tail"])
        n = PLAN["test_n"]
        for scenarios in data["profiles"].values():
            self.assertEqual(set(scenarios), set(OUTAGES))
            for label, row in scenarios.items():
                for count, mean in row["veto"].values():
                    self.assertGreaterEqual(count, PLAN["minimum_examples"])
                    self.assertLess(mean, 50)
                rules = row["rules"]
                self.assertEqual(set(rules), set(RULES))
                for name, r in rules.items():
                    cells = r["conditional"]
                    vectors = {field: {} for field in ("lower", "rate", "upper")}
                    for mode in MODES:
                        x = cells[mode]
                        k = x["successes"]
                        ref = rules["eager"]["conditional"][mode]["successes"]
                        self.assertEqual(k-ref, x["wins"]-x["losses"])
                        if name == "threshold":
                            self.assertLessEqual(x["wins"]+x["losses"], row["diagnostics"]["held_missions"])
                        vectors["rate"][mode] = k/n
                        vectors["lower"][mode] = beta.ppf(alpha, k, n-k+1) if k else 0.
                        vectors["upper"][mode] = beta.isf(alpha, k+1, n-k) if k < n else 1.
                    mission = r["mission"]
                    for field, x in vectors.items():
                        self.assertAlmostEqual(mission[field], lower_bound(OUTAGES[label], x, *DESIGN),
                                               places=10)
                    expected = ("pass" if mission["lower"] >= .95 else
                                "below" if mission["upper"] < .95 else "inconclusive")
                    self.assertEqual(mission["status"], expected)
