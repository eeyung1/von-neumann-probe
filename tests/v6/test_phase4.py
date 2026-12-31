from importlib.util import find_spec
import unittest
from unittest.mock import patch

if not (find_spec("numpy") and find_spec("scipy")):
    raise unittest.SkipTest("install research/v6/requirements.txt")

import numpy as np

from simulator.v6.audit4 import defective_acceptance, queue_audit, station_audit
from simulator.v6.design import EFFORT, anchors
from simulator.v6.lineage import Policy, run_policy, sample
from simulator.v6.logistics import (Case, Continuation, P4, clearance, compare_schedules,
                                    couple, downstream, simulate, switch, transport)
from simulator.v6.phase4 import cases, run


class LogisticsTests(unittest.TestCase):
    def setUp(self):
        self.d = Policy("carry", "ABC").hardware

    def test_phase3_limit(self):
        data = sample(200, 0, 3000, .9)
        for mode in ("binary", "carry"):
            for banks in ("AB", "ABC"):
                p = Policy(mode, banks)
                success, repeat, counts = run_policy(p, data, 1.5, .5)
                _, stats = simulate(p.hardware, data, Case(0, 1.5, 0, 0))
                np.testing.assert_array_equal(success, stats["joint"])
                np.testing.assert_array_equal(repeat, stats["repeated"])
                self.assertEqual(stats["any_bad"].sum(), counts["any_bad"])

    def test_return_time_and_energy(self):
        live = np.array([[False, True, True, True, True, True]])
        def route(scale, back):
            return transport(self.d, Case(0, scale, back, 0), live,
                             np.array([False]), np.zeros((1, 8)))
        _, _, lag, c = route(1.5, 1)
        _, _, fast, _ = route(1.5, 0)
        self.assertAlmostEqual(lag[0, 0], fast[0, 0])
        self.assertAlmostEqual(lag[0, 6]-fast[0, 6], 22.5)
        self.assertEqual(c["return_kwh"][0], 450)
        self.assertEqual(route(2.7, 1)[3]["resource_denied"][0], 2)
        self.assertEqual(route(2.7, 0)[3]["moved"][0], 2)

    def test_station_ties_and_idle_time(self):
        live = np.array([[True, True, False, True, True]])
        lag = np.array([[8., 0., 0., 0., 1.]])
        np.testing.assert_array_equal(clearance(live, lag, 2), [[10, 2, 0, 4, 6]])
        for case in ((-.1, 1, 0, 0), (1, -1, 0, 0), (0, 1, 2, 0), (0, 1, 1, -1)):
            with self.assertRaises(ValueError):
                Case(*case)

    def test_perfect_fleet_still_misses_target(self):
        data = sample(13, 0, 1, .9)
        for g, err in zip(data.gens, data.third_error):
            g.power.fill(False)
            g.build.fill(.9)
            g.defect.fill(False)
            g.votes.fill(.9)
            err.fill(False)
        case = Case(0, 1.5, 0, 2.5)
        three, adaptive = compare_schedules(data, case, "ABC")
        self.assertFalse(three["joint"][0])
        self.assertTrue(adaptive["binary"][0] and adaptive["joint"][0])
        # Of the first 17 eligible second shifts, two lack a terminal reservation.
        parents = np.delete(np.arange(64)//2, [15, 31, 47])
        active, _, _, _ = downstream(self.d, 5, parents, np.ones((1, 32), bool),
                                     np.zeros((1, 32)), 2.5)
        self.assertEqual(active.sum(), 47)
        data.gens[0].build[0, 0] = 0
        _, adaptive = compare_schedules(data, case, "ABC")
        self.assertFalse(adaptive["binary"][0])

    def test_common_founder_budget(self):
        for bank in ("AB", "ABC"):
            d = Policy("carry", bank).hardware
            binary = Continuation("binary", 5, True, "none", 0, d.third)
            self.assertEqual(binary.losses()[:2], d.losses()[:2])
            self.assertEqual(binary.debit, d.debit)
            self.assertAlmostEqual(anchors.reserved_effort(
                tuple(1-x for x in binary.losses()))+binary.debit, EFFORT, 9)
            released = np.array([[True, True], [False, True], [False, False]])
            np.testing.assert_array_equal(switch(d, Case(1, 2.7, 1, 0), released),
                                          [True, False, False])
            self.assertFalse(switch(d, Case(1, 1.5, 1, 0), released).any())


class PhaseFourTests(unittest.TestCase):
    def test_mission_level_sharing(self):
        data = sample(13, 0, 3, .9)
        for gen in data.gens:
            gen.reference[:, 0] = True
            gen.reference[:, 1] = False
        u = np.array([.1, .3, .8])
        c = couple(data, .5, u)
        self.assertTrue(c.third_open[0].all())
        self.assertFalse(c.third_open[1].any())
        np.testing.assert_array_equal(c.third_open[2], data.third_open[2])
        np.testing.assert_array_equal(couple(data, 0, u).third_open, data.third_open)
        self.assertAlmostEqual(defective_acceptance(.5),
                               (defective_acceptance(0)+defective_acceptance(1))/2)

    def test_independent_oracles(self):
        self.assertEqual(queue_audit(), 1024)
        self.assertEqual(station_audit(), 1536)

    def test_grid_and_replay(self):
        self.assertEqual(len(set(cases())), 24)
        with patch.dict(P4, check_seed=P4["screen_seed"]):
            with self.assertRaises(ValueError):
                run()
        with patch.dict(P4, screen_n=41, check_n=49, audit_n=101, block=40):
            report = run()
            self.assertEqual(report, run())
            self.assertTrue(set(report["worst"].values()) <= set(report["check"]))
            for name, row in report["paired"].items():
                for key, interval in row.items():
                    control, metric = key.rsplit("_", 1)
                    scores = report["check"][name]
                    self.assertEqual(interval["wins"]-interval["losses"],
                                     scores["adaptive_ABC"][metric]-scores[control][metric])
