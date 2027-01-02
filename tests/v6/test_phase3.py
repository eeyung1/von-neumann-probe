from collections import Counter
from importlib.util import find_spec
import unittest
from unittest.mock import patch

if not (find_spec("numpy") and find_spec("scipy")):
    raise unittest.SkipTest("install research/v6/requirements.txt")

import numpy as np

from simulator.v6.crossover import changes, discordant, sweep
from simulator.v6.design import EFFORT, anchors
from simulator.v6.lineage import P3, Policy, child_lag, dispatch, policies, run_policy, sample
from simulator.v6.mission import evaluate
from simulator.v6.phase3 import run, select
from simulator.v6.routing import Routing


class InheritanceTests(unittest.TestCase):
    def setUp(self):
        self.data = sample(103, 0, 1, .9)
        self.data.third_open.fill(False)
        self.data.handoff.fill(0)
        for gen, error in zip(self.data.gens, self.data.third_error):
            gen.power.fill(False)
            gen.build.fill(.8)
            gen.defect.fill(False)
            gen.reference.fill(True)
            gen.votes.fill(.8)
            error.fill(False)

    def test_transmission_and_rejection(self):
        p = Policy("binary", "AB")
        self.data.gens[0].defect[0, 0] = True
        for h, expected in ((0, 0), (1, 62)):
            success, repeat, c = run_policy(p, self.data, 1, h)
            self.assertFalse(success[0])
            self.assertEqual(repeat[0], bool(h))
            self.assertEqual(c["inherited_releases"], expected)
        self.data.gens[1].reference.fill(False)
        c = run_policy(p, self.data, 1, 1)[2]
        self.assertEqual((c["inherited_builds"], c["inherited_releases"]), (2, 0))

    def test_inspection_and_actual_reassigned_parent(self):
        self.data.gens[1].build[0, 0] = 0
        self.data.gens[1].defect[0, 2] = True
        self.data.gens[3].power.fill(True)
        # Parent 2 owns slot 2 and gains slot 0. Parent 3 takes slot 6.
        for mode, inherited in (("fixed", 1), ("carry", 2)):
            c = run_policy(Policy(mode, "AB"), self.data, 1, 1)[2]
            self.assertEqual(c["inherited_releases"], inherited)
        c = run_policy(Policy("carry", "ABC"), self.data, 1, 1)[2]
        self.assertEqual(c["any_bad"], 0)
        self.data.third_open.fill(True)
        c = run_policy(Policy("carry", "ABC"), self.data, 1, 1)[2]
        self.assertEqual(c["inherited_releases"], 2)

    def test_no_inheritance_preserves_phase_two(self):
        data = sample(17, 0, 2300, .9)
        for mode in ("parallel", "binary", "fixed"):
            p = Policy(mode, "AB")
            route = None if mode == "binary" else Routing(
                1.25 if mode == "parallel" else None, data.handoff)
            old, counts = evaluate(p.hardware, data.gens, route=route, diagnostics=True)
            a, b, _ = run_policy(p, data, 1.25, 0)
            np.testing.assert_array_equal(old, a)
            self.assertEqual(counts["repeated_bad"], b.sum())
            np.testing.assert_array_equal(a, run_policy(p, data, 1.25, 1)[0])

    def test_delay_cascades_and_recovers(self):
        self.data.gens[1].build[0, :2] = 0
        self.data.handoff.fill(10)
        c = run_policy(Policy("carry", "AB"), self.data, 1.5, .5)[2]
        self.assertEqual((c["moved"], c["queued"], c["wait_h"]), (4, 3, 225))
        self.assertEqual([c[f"delayed_G{i}"] for i in (4, 5, 6)], [4, 2, 1])
        self.assertEqual(c["joint"], 1)
        self.assertEqual(child_lag(50, 25), (25, 0))


class QueueTests(unittest.TestCase):
    def route(self, mode, scale, delay):
        d = Policy(mode, "AB").hardware
        live = np.array([[False, True, True, True, True, True]])
        c = Counter()
        _, active, lag = dispatch(d, mode, live, np.array([False]), delay, scale, c)
        return active, lag, c

    def test_strict_queue_and_capacity(self):
        delay = np.zeros((1, 8))
        for mode, moved in (("parallel", 2), ("strict", 1), ("carry", 2)):
            _, lag, c = self.route(mode, 1, delay)
            self.assertEqual(c["moved"], moved)
            self.assertEqual(c["queued"], int(mode != "parallel"))
            self.assertEqual(np.any(lag > 0), mode == "carry")
        delay[0, 0] = 12
        active, _, c = self.route("strict", 1, delay)
        self.assertFalse(active[0, 0])
        self.assertTrue(active[0, 6])
        self.assertEqual(c["queued"], 0)

    def test_mass_and_deadline(self):
        delay = np.full((1, 8), 12.)
        c = self.route("carry", 3.6, delay)[2]
        self.assertEqual((c["moved"], c["late_denied"]), (1, 1))
        self.assertEqual(self.route("carry", 3.7, delay)[2]["resource_denied"], 2)
        for p in policies():
            d = p.hardware
            d.validate()
            planned = anchors.reserved_effort(tuple(1-x for x in d.losses()))
            self.assertAlmostEqual(planned+d.debit, EFFORT, 9)


class StudyTests(unittest.TestCase):
    def test_exact_events_match_direct_replays(self):
        data = sample(12, 1, 3000, .9)
        binary = run_policy(Policy("binary", "AB"), data, 1, .5)[0]
        for mode in ("parallel", "strict"):
            p = Policy(mode, "AB")
            trace = {}
            start = run_policy(p, data, 1, .5, trace=trace)[0]
            cutoffs = (p.hardware.window-p.hardware.hours)/(15+data.handoff)
            events = changes(p, data, binary, cutoffs, trace["orphan"])
            grid = sweep(discordant(start, binary), events, len(binary), .001)["grid"]
            for x in (1, 1.12, 1.29, 1.47, 1.5):
                actual = discordant(run_policy(p, data, x, .5)[0], binary)
                for key in actual:
                    self.assertEqual(grid[f"{x:.2f}"][key], actual[key])

    def test_joint_optimization(self):
        a, b, c = policies()[:3]
        rows = {a.name: dict(joint=95, repeated=2), b.name: dict(joint=94, repeated=0),
                c.name: dict(joint=90, repeated=1)}
        old, new, _, frontier = select({"one": rows}, [a, b, c], 100)
        self.assertEqual((old, new), (a, b))
        self.assertEqual(frontier, sorted([a.name, b.name]))

    def test_seed_guard_and_replay(self):
        with patch.dict(P3, check_seed=P3["train_seed"]):
            with self.assertRaises(ValueError):
                run()
        with patch.dict(P3, train_n=83, check_n=130, crossing_n=99, block=100):
            self.assertEqual(run(), run())
