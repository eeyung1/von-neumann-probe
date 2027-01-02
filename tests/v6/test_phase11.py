"""Phase 11 deterministic transitions, path coupling and archived pilot audit."""
import json
import unittest

import numpy as np
from scipy.stats import beta

from research.v6.phase10.screen import lower_bound
from simulator.v6.phase11.mission import simulate
from simulator.v6.phase11.study import (
    DESIGN, MODES, OUTAGES, PLAN, POLICIES, RESULTS, block, inputs_for, manifest, verify_control)
from simulator.v6.phase11.workshops import Fleet, Policy, draws


class Transitions(unittest.TestCase):
    def test_invalid(self):
        for kwargs in (dict(initial=0), dict(initial=33), dict(initial=True),
                       dict(initial=1, batch=1), dict(initial=1, retain=1.01),
                       dict(initial=2, late=float("nan")), dict(initial=2, success=-.1)):
            with self.assertRaises(ValueError):
                Policy(**kwargs)

    def test_priority(self):
        fleet = Fleet(Policy(2), 2)
        live = np.array([[1, 1, 1, 1], [0, 1, 0, 1]], bool)
        lag = np.array([[2., 0., 0., 0.], [0., 1., 0., 0.]])
        keep = fleet.allocate(live, lag)
        np.testing.assert_array_equal(keep, [[0, 1, 1, 0], [0, 1, 0, 1]])
        np.testing.assert_array_equal(fleet.blocked, [2, 0])
        self.assertEqual(live.sum(), 6)

    def test_pending_retention_and_credit(self):
        fleet = Fleet(Policy(1, retain=0., late=1.), 1)
        events = draws(61100, 8, 1)
        fleet.advance(np.array([[True, True, True]]), np.array([[0., 0., 3.]]), events[0])
        self.assertEqual((fleet.active[0], fleet.pending[0], fleet.deferred[0]), (0, 1, 1))
        fleet.advance(np.array([[False]]), np.zeros((1, 1)), events[1])
        self.assertEqual((fleet.active[0], fleet.credit[0]), (1, 1))
        fleet.advance(np.array([[True]]), np.zeros((1, 1)), events[2])
        self.assertEqual((fleet.attempts[0], fleet.credit[0], fleet.pending[0]), (2, 0, 1))

    def test_batch_and_irrecoverable_loss(self):
        live = np.ones((2, 4), bool)
        event = draws(61100, 0, 2)[0]
        event.commissioning[:, :2] = [[.4, .7], [.8, .2]]
        event.blackout[:] = 1.
        for batch, expected in ((False, [3, 3]), (True, [4, 2])):
            fleet = Fleet(Policy(2, success=.5, fatal=.5, batch=batch), 2)
            fleet.advance(live, np.zeros_like(live), event)
            np.testing.assert_array_equal(fleet.active, expected)
            event.blackout[:] = 0.
            fleet.advance(live, np.zeros_like(live), event)
            event.blackout[:] = 1.
            fleet.advance(live, np.zeros_like(live), event)
            np.testing.assert_array_equal(fleet.active, [0, 0])
            np.testing.assert_array_equal(fleet.attempts, [2, 2])


def clean_mission():
    inputs, case = inputs_for(61100, "nominal", 4, 1)
    data = inputs[0]
    for gen in data.gens:
        gen.build[:] = 1.
        gen.defect[:] = False
        gen.power[:] = False
        gen.votes[:] = 1.
    for errors in data.third_error:
        errors[:] = False
    return inputs, case, draws(61100, 4, 1)


class IntegratedMissions(unittest.TestCase):
    def test_binary_and_partial_capacity(self):
        inputs, case, events = clean_mission()
        for event in events:
            event.commissioning[:] = .1
        # A single commissioning miss on the last boundary loses two
        # terminal opportunities, without invalidating the mission.
        events[4].commissioning[0, 0] = .9
        outcomes, metrics = simulate(inputs, case, Policy(1, success=.5), events)
        self.assertTrue(metrics["binary"][0])
        self.assertEqual(metrics["active_g6"][0], 31)
        self.assertEqual(metrics["blocked_parents"][0], 1)
        self.assertEqual(outcomes["two"]["conforming"][0], 62)
        self.assertTrue(outcomes["two"]["joint"][0])
        stalled, m = simulate(inputs, case, Policy(1, success=0.), events)
        self.assertEqual(m["active_g6"][0], 1)
        self.assertEqual(m["attempts"][0], 5)
        self.assertEqual(stalled["two"]["conforming"][0], 2)
        self.assertTrue(stalled["two"]["short"][0])

    def test_late_credit_cannot_build_early(self):
        fleet = Fleet(Policy(1), 1)
        events = draws(61100, 7, 1)
        fleet.advance(np.ones((1, 2), bool), np.array([[0., 1.]]), events[0])
        self.assertEqual(fleet.active[0], 1)
        self.assertEqual(fleet.attempts[0], 0)
        fleet.advance(np.zeros((1, 2), bool), np.zeros((1, 2)), events[1])
        self.assertEqual(fleet.active[0], 2)
        self.assertEqual(fleet.attempts[0], 1)

    def test_late_commission_waits_past_g6(self):
        inputs, case, events = clean_mission()
        for event in events:
            event.delay[:] = .9
        events[-1].delay[:] = .1
        outcomes, metrics = simulate(inputs, case, Policy(1, late=.5), events)
        self.assertEqual(metrics["active_g6"][0], 16)
        self.assertEqual(metrics["commissioned"][0], 15)
        self.assertEqual(outcomes["two"]["conforming"][0], 32)
        self.assertFalse(outcomes["two"]["joint"][0])

    def test_rejected_child_and_unsafe_release(self):
        inputs, case, events = clean_mission()
        data = inputs[0]
        data.gens[0].build[0, 1] = 0.
        data.gens[0].build[0, 2] = 0.
        outcomes, metrics = simulate(inputs, case, Policy(1), events)
        self.assertFalse(metrics["binary"][0])
        self.assertTrue(outcomes["two"]["short"][0])
        self.assertLess(metrics["attempts"][0], 31)
        inputs, case, events = clean_mission()
        data = inputs[0]
        data.gens[0].defect[0, 0] = True
        data.gens[0].reference[:] = True
        data.third_open[:] = True
        outcomes, _ = simulate(inputs, case, Policy(32), events)
        self.assertTrue(outcomes["two"]["bad"][0])
        self.assertFalse(outcomes["two"]["joint"][0])

    def test_all_scenarios_and_service_modes(self):
        for label in OUTAGES:
            inputs, case = inputs_for(61100, label, 0, 75)
            events = draws(61100, 0, 75)
            baseline, _ = simulate(inputs, case, POLICIES["reference"], events)
            verify_control(inputs, case, baseline)
            lost, metrics = simulate(inputs, case, Policy(32, fatal=1.), events)
            self.assertTrue(metrics["fatal"].all())
            self.assertTrue(all(v["short"].all() for v in lost.values()))

    def test_paired_reproducibility(self):
        args = (61100, "severe", 1, 100)
        self.assertEqual(block(args), block(args))


class Audit(unittest.TestCase):
    def test_saved_results_against_beta_and_linear_program(self):
        data = json.loads(RESULTS.read_text())
        self.assertEqual(data["files"], manifest())
        self.assertEqual(data["plan"], PLAN)
        self.assertEqual(set(data["policies"]), set(POLICIES))
        n = PLAN["n"]
        alpha = .05/(2*len(OUTAGES)*len(POLICIES)*len(MODES))
        self.assertEqual(data["tail"], alpha)
        for name, scenarios in data["policies"].items():
            self.assertEqual(set(scenarios), set(OUTAGES))
            for label, row in scenarios.items():
                fleet = row["fleet"]
                self.assertLessEqual(fleet["commissioned"], fleet["attempts"])
                self.assertLessEqual(fleet["attempts"], 32*n)
                if name == "reference":
                    self.assertEqual(fleet["blocked"], 0)
                cells = row["conditional"]
                self.assertEqual(set(cells), set(MODES))
                for mode, x in cells.items():
                    k = x["successes"]
                    base = data["policies"]["reference"][label]["conditional"][mode]
                    self.assertEqual(k-base["successes"], x["wins"]-x["losses"])
                    self.assertEqual(k, n-x["short"]-x["bad"]+x["overlap"])
                    self.assertLessEqual(x["passed_with_block"], min(k, fleet["blocked"]))
                    self.assertEqual(x["rate"], k/n)
                    self.assertAlmostEqual(x["lower"], beta.ppf(alpha, k, n-k+1), places=12)
                    self.assertAlmostEqual(x["upper"], beta.isf(alpha, k+1, n-k), places=12)
                result = row["mission"]
                for field in ("rate", "lower", "upper"):
                    lp = lower_bound(OUTAGES[label], {m: x[field] for m, x in cells.items()}, *DESIGN)
                    self.assertAlmostEqual(result[field], lp, places=10)
                expected = ("pass" if result["lower"] >= .95 else
                            "below" if result["upper"] < .95 else "inconclusive")
                self.assertEqual(result["status"], expected)
