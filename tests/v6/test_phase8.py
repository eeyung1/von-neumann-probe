"""Independent examples for the Phase 8 dispatch and selection rules."""
import heapq
import json
import unittest
from unittest.mock import patch

import numpy as np
from scipy.stats import beta

from simulator.v6.phase7.study import block_run
from simulator.v6.phase8.emergency import (PLAN8, Router, corners, provision, risk,
                                          rule, station_mix, trigger)
from simulator.v6.phase8.study import LOCK, block, manifest, select, surface, validate


class EmergencyTests(unittest.TestCase):
    def test_reservation(self):
        policy, cost = provision(2)
        self.assertEqual(cost, dict(kg=99.95, kwh=19933.46, max_draw_per_module_kwh=260.))
        self.assertAlmostEqual(policy.charge - provision(0)[0].charge, .8)
        with self.assertRaises(ValueError):
            provision(3)

    def test_posterior_and_alarm(self):
        for q in (.5, .9, .99):
            for alarm in (.01, .025, .05):
                for m in (0, 1, 2):
                    cutoff = rule(m, q, alarm)
                    for k in range(41):
                        p = min(1., .1 + beta.ppf(q, k+1, 41-k))
                        self.assertEqual(k >= cutoff, risk(p, m) >= alarm)
        self.assertEqual(trigger(0., 0), 1.)
        self.assertEqual(trigger(1., 41), 0.)
        self.assertAlmostEqual(trigger(.1, 1), 1-.9**40)

    def test_station_mixture(self):
        self.assertEqual(station_mix(1, 1, 1, 0, 1), (0, 0, 0, 0))
        self.assertAlmostEqual(station_mix(1, 1, 0, .05, 2)[3], .95*.98**2)
        for m in (0, 1, 2):
            for r, c, d in corners(.01):
                w = station_mix(.01, r, c, d, m)
                both = (1-c)*.01*r+c*min(.01, r)
                self.assertAlmostEqual(sum(w), 1-both+(.98**2*(1-d)*both if m == 2 else 0))
        self.assertIn(.01, {x[0] for x in corners(.01)})

    def test_queue_against_event_heap(self):
        rng = np.random.default_rng(890)
        normal = np.array([1, 0, 0, 0, 2, 1]*5)
        emergency = np.array([1, 2, 1, 0, 0, 0]*5)
        ready = rng.random((30, 37)) > .15
        ready[:6] = True
        ready[-1] = False
        lag = rng.integers(0, 40, ready.shape)
        route = Router(np.zeros((30, 3), bool), normal, emergency)
        stats = {}
        actual = route(ready, lag, 2.5, 2, stats)
        expected = np.zeros(ready.shape)
        for i, row in enumerate(ready):
            heap = [(0, j, 100) for j in range(normal[i])]
            heap.extend((6, j+2, 16) for j in range(emergency[i]))
            heapq.heapify(heap)
            for j in sorted(np.flatnonzero(row), key=lag[i].__getitem__):
                if not heap:
                    expected[i, j] = np.inf
                    continue
                t, lane, left = heapq.heappop(heap)
                end = max(t, lag[i, j])+2.5
                expected[i, j] = end
                if left > 1:
                    heapq.heappush(heap, (end, lane, left-1))
        np.testing.assert_equal(actual, expected)
        np.testing.assert_equal(stats["emergency_missions"], ready.any(axis=1) & (emergency > 0))

    def test_phase7_equivalence_without_modules(self):
        for name in ("nominal", "severe", "expensive"):
            prev = block_run(("stress", name, 811, 0, 501))[1]["conditional"]
            with patch.dict(PLAN8, stress_seed=811):
                counts = block(("stress", name, 0, 501, dict(modules=0)))[1]
            for (_, mode, alarm), k in counts.items():
                self.assertEqual(k, prev[("on_" if alarm else "off_")+mode])

    def test_extrema(self):
        cells = {mode: {"off": {"x": a}, "on": {"x": b}} for mode, a, b in
                 (("two", .8, .98), ("one", .6, .4), ("mixed", .73, .7), ("island", .7, .4))}
        worst = surface(cells, .01, 2, 4, "x")
        for b, r, c, d in np.random.default_rng(887).random((100, 4)):
            t = trigger(max(0, .01+.2*b-.1), 4)
            weights = station_mix(.01, r*.02, c, d*.05, 2)
            value = sum(w*((1-t)*cell["off"]["x"]+t*cell["on"]["x"])
                        for w, cell in zip(weights, cells.values()))
            self.assertLessEqual(worst["value"], value+1e-12)

    def test_manifest_and_small_replay(self):
        self.assertEqual(manifest(), json.loads(LOCK.read_text())["files"])
        with patch.dict(PLAN8, screen_seed=811, direct_seed=812, stress_seed=813,
                        screen_n=70, direct_n=63, stress_n=65, block=40):
            record = select()
            self.assertEqual(len(record["scores"]), 27)
            report = validate(record)
            self.assertEqual(len(report["scenarios"]), 5)
            with self.assertRaisesRegex(ValueError, "selection mismatch"):
                validate(dict(record, selected={}))
            with self.assertRaisesRegex(ValueError, "lock mismatch"):
                validate(dict(record, files={}))
            with patch.dict(PLAN8, direct_seed=811), self.assertRaises(ValueError):
                manifest()
