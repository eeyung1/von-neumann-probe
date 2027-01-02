from concurrent.futures import ThreadPoolExecutor
from heapq import heappop, heappush
from importlib.util import find_spec
import unittest
from unittest.mock import patch

if not (find_spec("numpy") and find_spec("scipy")):
    raise unittest.SkipTest("install research/v6/requirements.txt")

import numpy as np

from simulator.v6.adaptive import (P5, STRATEGIES, TERMINAL, budget, decisions,
                                   evaluate, observations, reassign, stations)
from simulator.v6.design import EFFORT, anchors
from simulator.v6.lineage import sample
from simulator.v6.logistics import Case, compare_schedules
from simulator.v6.phase5 import grid, run, worst_cells, outage_curves

STRATEGY = {s.name: s for s in STRATEGIES}


class DecisionTests(unittest.TestCase):
    def test_prefixes_and_ties(self):
        evidence = np.array([[False, True, False, True, True, False],
                             [False, True, False, False, False, False]])
        live = decisions(evidence)
        np.testing.assert_array_equal(live[0], [False, True, False, True, True, True])
        np.testing.assert_array_equal(live[0, :3], live[1, :3])
        self.assertFalse(live[1, 3:].any())

    def test_funding_and_common_prefix(self):
        for s in STRATEGIES:
            self.assertEqual(budget(s, True)[1][0].tolist(), budget(s, False)[1][0][:2].tolist())
            for binary in (False, True):
                d, losses = budget(s, binary)
                funded = anchors.reserved_effort(tuple(1-np.concatenate(losses)))
                self.assertAlmostEqual(funded+d.debit+s.charge, EFFORT, 9)

    def test_no_hidden_choice_access(self):
        data = sample(11, 0, 30, .9)
        with patch.dict(P5["regimes"]["nominal"], signal=1):
            independent = observations(data, 11, 0, Case(0, 1.5, 1, 0), P5["regimes"]["nominal"])
            shared = observations(data, 11, 0, Case(1, 1.5, 1, 0), P5["regimes"]["nominal"])
        self.assertTrue(independent[1].all())
        self.assertFalse(shared[1].any())
        for draw in (independent, shared):
            draw[1].fill(False)
        case = Case(.5, 1.5, 1, 0)
        left = evaluate(STRATEGY["target"], independent, case)
        right = evaluate(STRATEGY["target"], shared, case)
        for k in left:
            np.testing.assert_array_equal(left[k], right[k])
        self.assertFalse(left["third_builds"].any())

    def test_phase4_bridge(self):
        data = sample(17, 0, 1600, .9)
        for c in (Case(.5, 1.5, 1, 0), Case(.5, 1.5, 1, 2.5), Case(.5, 2.7, 1, 0)):
            inputs = observations(data, 17, 0, c, P5["regimes"]["nominal"])
            fixed, switched = compare_schedules(inputs[0], c, "ABC")
            for expected, name in ((fixed, "fixed_one"), (switched, "phase4")):
                actual = evaluate(STRATEGY[name], inputs, c)
                for field in ("joint", "repeated", "binary", "moved", "missed"):
                    np.testing.assert_array_equal(actual[field], expected[field])


class SchedulingTests(unittest.TestCase):
    def test_heap_oracle_with_outages_and_ties(self):
        rng = np.random.default_rng(413)
        for width in (8, 16, 32):
            ready = rng.random((128, width)) < .8
            lag = rng.integers(0, 21, ready.shape)
            backup = rng.random(128) < .5
            for service in (0, 2.5, 4):
                actual = stations(ready, lag, service, backup)
                for r in range(128):
                    free = [0.]*(1+int(backup[r]))
                    expected = np.zeros(width)
                    for i in sorted(np.flatnonzero(ready[r]), key=lambda i: (lag[r, i], i)):
                        expected[i] = max(heappop(free), lag[r, i])+service
                        heappush(free, expected[i])
                    np.testing.assert_array_equal(expected, actual[r])

    def test_ceiling_and_backup_loss(self):
        data = sample(101, 0, 2, .9)
        for gen, errors in zip(data.gens, data.third_error):
            gen.build.fill(.9)
            gen.power.fill(False)
            gen.defect.fill(False)
            gen.votes.fill(.8)
            errors.fill(False)
        c = Case(0, 1.5, 1, 2.5)
        inputs = observations(data, 101, 0, c, P5["regimes"]["nominal"])
        inputs[2][1, 2] = False
        one = evaluate(STRATEGY["fixed_one"], inputs, c)
        two = evaluate(STRATEGY["fixed_two"], inputs, c)
        np.testing.assert_array_equal(one["missed"], [14, 14])
        np.testing.assert_array_equal(two["missed"], [0, 14])
        np.testing.assert_array_equal(two["joint"], [True, False])

    def test_reassign_only_second_jobs_within_budget(self):
        d, _ = budget(STRATEGY["target"], False)
        ready = np.ones((1, 32), bool)
        ready[0, :5] = False
        second = np.full(ready.shape, 2*d.window)
        handoff = np.full((1, 3), 12.)
        for scale, expected in ((1.5, 3), (2.7, 0)):
            ids, used = reassign(d, Case(0, scale, 1, 0), ready, second, handoff)
            self.assertEqual(used[0], expected)
            first = np.diff(TERMINAL, prepend=-1) != 0
            np.testing.assert_array_equal(ids[0, first], TERMINAL[first])
            active = ids[0, ready[0, ids[0]]]
            self.assertLessEqual(np.bincount(active).max(), 2)
        second[0, [7, 15, 23]] += .01
        self.assertEqual(reassign(d, Case(0, 1.5, 1, 0), ready, second, handoff)[1][0], 0)

    def test_late_routing_rescues_terminal_count(self):
        data = sample(61, 0, 1, .9)
        for gen, errors in zip(data.gens, data.third_error):
            gen.build.fill(.9)
            gen.power.fill(False)
            gen.defect.fill(False)
            gen.votes.fill(.8)
            errors.fill(False)
        data.gens[4].build[0, :6] = 0
        c = Case(0, 1.5, 1, 2.5)
        inputs = observations(data, 61, 0, c, P5["regimes"]["nominal"])
        self.assertFalse(evaluate(STRATEGY["dynamic"], inputs, c)["joint"][0])
        target = evaluate(STRATEGY["target"], inputs, c)
        self.assertEqual(target["late_moves"][0], 3)
        self.assertTrue(target["joint"][0])


class RobustnessTests(unittest.TestCase):
    def test_outage_polynomial(self):
        from itertools import product
        rows = {}
        for bits in product("01", repeat=3):
            # 0.25 benefit minus probability of a G6 outage.
            rows["".join(bits)] = dict.fromkeys(("difference", "lower", "upper"),
                                               .25-int(bits[-1]))
        for curve in outage_curves(rows).values():
            np.testing.assert_allclose(curve["roots"], [.25])

    def test_small_residual_coefficients(self):
        a, b = .030122654668340024, -.581388148397293
        rows = {f"{i:03b}": dict.fromkeys(("difference", "lower", "upper"),
                                         b if i % 2 else a) for i in range(8)}
        for curve in outage_curves(rows).values():
            self.assertEqual(len(curve["coefficients"]), 2)
            np.testing.assert_allclose(curve["roots"], [a/(a-b)])

    def test_highest_loss_with_tie(self):
        screen = {name: {"scores": {s.name: {"loss": loss} for s in STRATEGIES}}
                  for name, loss in (("A", 1), ("C", 10), ("B", 10))}
        self.assertEqual(set(worst_cells(screen).values()), {"B"})

    def test_grid_seed_and_parallel_replay(self):
        self.assertEqual(len(grid()), 36)
        with patch.dict(P5, check_seed=P5["screen_seed"]):
            with self.assertRaises(ValueError):
                run()
        with patch.dict(P5, screen_n=7, outage_n=12, primary_n=13, check_n=8, block=9):
            report = run()
            with ThreadPoolExecutor(max_workers=2) as pool:
                self.assertEqual(report, run(pool.map))
            self.assertTrue(set(report["worst"].values()) <= set(report["check"]))
            for policy, key in report["worst"].items():
                scores = report["screen"]
                self.assertEqual(scores[key]["scores"][policy]["loss"],
                                 max(c["scores"][policy]["loss"] for c in scores.values()))
            self.assertEqual(report["check"][P5["primary"]]["n"], 13)
