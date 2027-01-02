from importlib.util import find_spec
from itertools import product
import unittest
from unittest.mock import patch

if not (find_spec("numpy") and find_spec("scipy")):
    raise unittest.SkipTest("install research/v6/requirements.txt")

import numpy as np
from simulator.v6.design import Design, EFFORT, PLAN, anchors
from simulator.v6.mission import draw, evaluate, factor, latent_states
from simulator.v6.phase2 import run
from simulator.v6.routing import PHASE, Routing


THREE = Design("three", 5, True, "none")


class PersistenceTests(unittest.TestCase):
    def test_endpoints_and_slot_randomness(self):
        fresh = draw(43, 0, 1000, "shared")
        locked = draw(43, 0, 1000, "shared", rho=1)
        for a, b in zip(fresh, locked):
            for field in ("power", "multiplier", "depot", "reference"):
                np.testing.assert_array_equal(getattr(b, field), getattr(locked[0], field))
            for field in ("votes", "build", "defect"):
                np.testing.assert_array_equal(getattr(a, field), getattr(b, field))
        for rho in (-.01, 1.1, float("nan")):
            with self.assertRaises(ValueError):
                draw(1, 0, 1, "shared", rho=rho)

    def test_stationarity_and_lag(self):
        matrix = np.array(PLAN["shared_correlation"])
        z = np.random.default_rng(101).standard_normal((50000, 2, 5))
        transform = factor(matrix)
        np.testing.assert_array_equal(latent_states(z, transform), z @ transform.T)
        for scope in ("all", "references"):
            x = latent_states(z, transform, .9, scope)
            np.testing.assert_allclose(np.cov(x[:, 1].T), matrix, atol=.025)
            expected = matrix if scope == "all" else (
                matrix[:, 3:] @ np.linalg.solve(matrix[3:, 3:], matrix[3:]))
            np.testing.assert_allclose(x[:, 0].T @ x[:, 1]/len(x), .9*expected, atol=.025)

    def test_repeated_bad_is_mission_count(self):
        gens = draw(1, 0, 1, "shared")
        for gen in gens:
            gen.power.fill(False)
            gen.reference.fill(True)
            gen.defect.fill(False)
            gen.build.fill(.5)
        for g in (0, 2, 4):
            gens[g].defect.fill(True)
        result, counts = evaluate(THREE, gens, diagnostics=True)
        self.assertFalse(result[0])
        self.assertEqual((counts["bad"], counts["repeated_bad"]), (1, 1))


class RoutingTests(unittest.TestCase):
    def test_every_parent_mask(self):
        live = np.array(list(product((False, True), repeat=6)))
        outage = np.zeros(len(live), dtype=bool)
        zero = np.zeros((len(live), 8))
        fixed = Routing(None, zero)(THREE, live, outage, {})
        flex = Routing(0, zero)(THREE, live, outage, {})
        np.testing.assert_array_equal(fixed, live[:, PHASE["g3_owners"]])
        np.testing.assert_array_equal(flex.sum(axis=1), np.minimum(8, 2*live.sum(axis=1)))
        self.assertTrue(np.all(flex[fixed]))
        for scale in (2, 4):
            counts = {}
            blocked = Routing(scale, zero)(THREE, live, outage, counts)
            np.testing.assert_array_equal(blocked, fixed)
            self.assertGreater(counts["time_denied" if scale == 2 else "resource_denied"], 0)
            self.assertEqual(counts["transfer_h"], 0)
        counts = {}
        Routing(1, zero)(THREE, live, ~outage, counts)
        self.assertEqual(counts["orphaned"], 0)

    def test_cutoff_and_reuse(self):
        live = np.array([[False, True, True, True, True, False]])
        handoff = np.zeros((1, 8))
        handoff[0, 0] = THREE.window-THREE.hours-15 + .001
        handoff[0, 5] = THREE.window-THREE.hours-15
        counts = {}
        slots = Routing(1, handoff)(THREE, live, np.array([False]), counts)
        self.assertFalse(slots[0, 0])
        self.assertTrue(slots[0, 5] and slots[0, 6])
        self.assertEqual(counts["time_denied"], 1)
        self.assertEqual(counts["transfer_kg"], 1.3)
        self.assertEqual(counts["transfer_kwh"], 600)
        self.assertAlmostEqual(counts["transfer_h"], THREE.window-THREE.hours+15)

    def test_prevention_budget(self):
        for setup in PHASE["setup_effort"]:
            d = Design("three", 5, True, "none", setup)
            d.validate()
            effort = anchors.reserved_effort(tuple(1-x for x in d.losses()))
            self.assertAlmostEqual(effort + d.debit, EFFORT, 9)
            self.assertEqual(d.losses()[9:], THREE.losses()[9:])
        with self.assertRaises(ValueError):
            Design("three", 5, True, "none", 20).validate()
        with self.assertRaises(ValueError):
            Design("binary", 5, True, "none", 1)


class PhaseTests(unittest.TestCase):
    def test_pair_accounting_and_replay(self):
        with patch.dict(PHASE, missions=231, block=200):
            result = run()
            self.assertEqual(result, run())
        envs = result["environments"]
        self.assertAlmostEqual(result["tail_alpha"]*4*169, .05)
        for env in envs.values():
            cells = env["cells"]
            self.assertEqual(cells["setup0_scale2"]["joint"], cells["fixed"]["joint"])
            for key, p in env["contrasts"].items():
                a, b = key.split("_vs_")
                other = envs["fresh"]["cells"]["pilot_AB"] if b == "fresh" else cells[b]
                self.assertEqual(p["wins"]-p["losses"], cells[a]["joint"]-other["joint"])
                self.assertLessEqual(p["lower"], p["difference"])
                self.assertGreaterEqual(p["upper"], p["difference"])

    def test_no_pilot_reuse(self):
        with patch.dict(PHASE, seed=PLAN["check_seed"]):
            with self.assertRaises(ValueError):
                run()
