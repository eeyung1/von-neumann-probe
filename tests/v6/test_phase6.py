from copy import deepcopy
from heapq import heappop, heappush
from importlib.util import find_spec
import json
import unittest
from unittest.mock import patch

if not (find_spec("numpy") and find_spec("scipy")):
    raise unittest.SkipTest("install research/v6/requirements.txt")

import numpy as np

from simulator.v6.capacity import (Dispatch, Layout, P6, alternatives, availability,
                                   capacity, delayed_queue, forecast, primitive_draws)
from simulator.v6.lineage import sample
from simulator.v6.phase6 import (BASELINE, LOCK, P5, Case, audit_limit, evaluate, fit,
                                manifest, menu, observations, select, summarize, validate)


class CapacityTests(unittest.TestCase):
    def test_envelope(self):
        self.assertEqual(len(menu()), 10)
        self.assertFalse(Layout(2, 1).reservation()["feasible"])
        self.assertEqual(Layout(1, 1).reservation(), dict(kg=99.3, kwh=19633.46, feasible=True))
        with self.assertRaises(ValueError):
            Layout(0, 1)
        self.assertEqual(capacity(np.inf, 2.5), 49)
        self.assertEqual(capacity(6., 2.5), 61)
        self.assertEqual(capacity(44., 2.5), 49)

    def test_availability_and_common_loss(self):
        u = np.array([[.01, .9, .9], [.12, .9, .9], [.12, .05, .01], [.9, .2, .1]])
        delays, attempts = availability(Layout(1, 1), u, .4, .25)
        np.testing.assert_array_equal(delays, [np.inf, 6, np.inf, 0])
        np.testing.assert_array_equal(attempts, [True, True, True, False])
        hot, _ = availability(Layout(2, 0), u, .4, .25)
        np.testing.assert_array_equal(hot, [np.inf, 0, np.inf, 0])
        self.assertTrue(np.isinf(availability(Layout(2, 0), u, 1, 1)[0]).all())

    def test_history_uses_no_future_draws(self):
        history = np.full((2, 40, 3), .9)
        history[0, :2, 0] = .1
        risk = forecast(Layout(1, 0), history, .2, .25, 2.5)
        np.testing.assert_allclose(risk, [3/42, 1/42])
        regime = P5["regimes"]["degraded"]
        case = Case(.5, 1.5, 1, 2.5)
        inputs = observations(sample(101, 0, 2, .9), 101, 0, case, regime)
        for gen in inputs[0].gens:
            gen.power.fill(False)
            gen.build.fill(.9)
            gen.defect.fill(False)
            gen.votes.fill(.9)
        inputs[0].third_error[0].fill(False)
        for actual in (np.zeros((2, 3, 3)), np.full((2, 3, 3), .9)):
            rows = dict(alternatives(Layout(1, 0), inputs, case, (history, actual), .2, .25, [.05]))
            np.testing.assert_array_equal(rows[.05]["binary"], [True, False])

    def test_delayed_queue_against_heap(self):
        rng = np.random.default_rng(53)
        ready = rng.random((150, 32)) < .8
        lag = rng.integers(0, 50, ready.shape)
        delay = rng.choice([0, 6, np.inf], len(lag))
        actual = delayed_queue(ready, lag, 2.5, delay)
        for i in range(len(delay)):
            queue = [0., delay[i]]
            expected = np.zeros(32)
            for j in sorted(np.flatnonzero(ready[i]), key=lambda j: (lag[i, j], j)):
                expected[j] = max(lag[i, j], heappop(queue))+2.5
                heappush(queue, expected[j])
            np.testing.assert_array_equal(actual[i], expected)

    def test_primary_continues_and_failed_attempts_count(self):
        cold = Dispatch(np.array([[6.], [np.inf], [6.]]), np.ones((3, 1), bool))
        state = {}
        ready = np.ones((3, 5), bool)
        ready[2] = False
        end = cold(ready, np.zeros_like(ready, dtype=float), 2.5, 0, state)
        np.testing.assert_array_equal(state["attempts"], [1, 1, 0])
        np.testing.assert_array_equal(state["starts"], [1, 0, 0])
        np.testing.assert_array_equal(end[0], [2.5, 5, 7.5, 8.5, 10])
        self.assertEqual(end[1, 4], 12.5)

    def test_phase5_bridge(self):
        for label in ("nominal", "degraded", "severe"):
            regime = P5["regimes"][label]
            data = sample(43, 0, 1200, regime["rho"])
            draws = primitive_draws(43, 0, 1200, 40)
            for scale in (1.5, 2.7):
                c = Case(.5, scale, 1, 2.5)
                inputs = observations(data, 43, 0, c, regime)
                baseline = evaluate(BASELINE, inputs, c)
                rows = dict(alternatives(Layout(1, 0), inputs, c, draws,
                                         regime["backup_outage"], .25, [1.]))
                for k, v in baseline.items():
                    np.testing.assert_array_equal(rows[1.][k], v)


class ConfirmationTests(unittest.TestCase):
    def test_freeze(self):
        lock = json.loads(LOCK.read_text())
        self.assertEqual(lock["files"], manifest())
        self.assertEqual(select(lock["training"]), (lock["selected"], lock["scores"]))
        self.assertEqual(lock["selected"], min(lock["scores"], key=lambda k: (
            max(s[k]["loss"] for s in lock["training"].values()),
            sum(s[k]["loss"] for s in lock["training"].values()),
            lock["scores"][k]["kg"], lock["scores"][k]["kwh"], k)))
        altered = deepcopy(lock)
        altered["files"].clear()
        with self.assertRaises(ValueError):
            validate(altered)
        altered = deepcopy(lock)
        altered["selected"] = "changed"
        with self.assertRaises(ValueError):
            validate(altered)

    def test_rate_alone_cannot_pass(self):
        a = .05/15
        self.assertEqual(audit_limit(0, 1000, a), 0.)
        self.assertLess(audit_limit(950000, 1000000, a), .95)
        self.assertGreater(audit_limit(960000, 1000000, a), .95)
        row = dict(proposal={"joint": 980}, phase5={"joint": 980}, pairs={"wins": 0, "losses": 0})
        r = summarize(row, "proposal", 1000, a)
        self.assertTrue(r["target_met"])
        self.assertFalse(r["improved"])

    def test_disjoint_seeds_and_fixture_replay(self):
        with patch.dict(P6, validation_seed=P6["selection_seed"]):
            with self.assertRaises(ValueError):
                fit()
        with patch.dict(P6, selection_seed=91, validation_seed=92, mechanism_seed=93,
                        selection_n=50, validation_n=60, mechanism_n=30, block=29):
            lock = fit()
            self.assertEqual(validate(lock), validate(lock))
