from concurrent.futures import ThreadPoolExecutor
from importlib.util import find_spec
from itertools import product
import json
import unittest
from unittest.mock import patch

if not (find_spec("numpy") and find_spec("scipy")):
    raise unittest.SkipTest("install research/v6/requirements.txt")

import numpy as np
from scipy.stats import binom

from simulator.v6.capacity import Layout, P6, alternatives, primitive_draws
from simulator.v6.phase6 import BASELINE, Case, P5, evaluate, observations, sample
from simulator.v6.phase7.stress import (STATES, bounds, decision, envelope,
                                      point, trigger, weights)
from simulator.v6.phase7.study import (LOCK7, PLAN7, block_run, conditional_counts,
                                     freeze, run)


class IntegrationTests(unittest.TestCase):
    def test_trigger_against_binomial_tail(self):
        for q in (0, .01, .05, .15, .4, .99, 1):
            self.assertAlmostEqual(trigger(q), binom.sf(1, 40, q))
        self.assertLess(2/42, .05)
        self.assertGreater(3/42, .05)

    def test_joint_station_law(self):
        for p, r, coupling in product((0, .01, .4, 1), (0, .02, 1), (0, .7, 1)):
            a, b, c, d = weights(p, -.03, r, coupling)
            both = (1-coupling)*p*r + coupling*min(p, r)
            self.assertAlmostEqual(a+b+c+d, 1-both)
            self.assertAlmostEqual(b+d, 1-p-r+both)
            self.assertGreaterEqual(min(a, b, c, d), 0)
        self.assertEqual(weights(1, 0, 1, 1), (0, 0, 0, 0))
        with self.assertRaises(ValueError):
            weights(.1, 0, -.01, 1)

    def test_continuous_envelope_contains_interior(self):
        rng = np.random.default_rng(12)
        for p in (0, .01, .4, 1):
            for _ in range(8):
                cells = {key: bounds(int(rng.integers(1001)), 1000, .001) for key in STATES}
                extreme = envelope(cells, p, [-.1, .1], [0, .02], [0, 1])
                for b, r, c in product(np.linspace(-.1, .1, 5), np.linspace(0, .02, 5), (0, .3, 1)):
                    x = point(cells, p, b, r, c)
                    for key in extreme:
                        self.assertLessEqual(extreme[key][key], x[key]+1e-12)

    def test_decisions_and_strict_gain(self):
        self.assertEqual(decision(.95, .98, .95), "pass")
        self.assertEqual(decision(.94, .95, .95), "inconclusive")
        self.assertEqual(decision(.92, .949, .95), "below")


class FreezeTests(unittest.TestCase):
    def test_frozen_inputs_and_disjoint_seeds(self):
        self.assertEqual(freeze(), json.loads(LOCK7.read_text()))
        self.assertEqual(freeze()["tails"], 60)
        with patch.dict(PLAN7, confirmation_seed=P6["validation_seed"]):
            with self.assertRaises(ValueError):
                freeze()
        with patch.dict(PLAN7, policy="hot1_cold1_risk0.05"):
            with self.assertRaises(ValueError):
                freeze()

    def test_direct_comparator_and_structural_ties(self):
        for name, spec in P6["scenarios"].items():
            cfg = P5["regimes"][spec["regime"]]
            case = Case(spec["copy"], spec["scale"], 1, 2.5)
            data = sample(149, 0, 450, cfg["rho"])
            baseline = evaluate(BASELINE, observations(data, 149, 0, case, cfg), case)
            _, row = block_run(("confirmation", name, 149, 0, 450))
            for key in ("joint", "repeated", "binary", "bad"):
                self.assertEqual(row["phase5"][key], baseline[key].sum())
            if name in ("nominal", "expensive"):
                self.assertEqual(row["pairs"]["wins"]+row["pairs"]["losses"], 0)

    def test_conditional_replay_matches_actual_policy(self):
        p = .15
        cfg = P5["regimes"]["degraded"]
        for scale in (1.5, 2.7):
            case = Case(.5, scale, 1, 2.5)
            data = sample(179, 0, 800, .9)
            inputs = observations(data, 179, 0, case, cfg)
            history, actual = primitive_draws(179, 0, 800, 40)
            saved = actual.copy()
            conditional = conditional_counts(inputs, case, actual, p, .25)
            np.testing.assert_array_equal(actual, saved)
            for on, available in product((False, True), repeat=2):
                actual[:, 2, 0] = .99 if available else 0.
                history[:, :, 0] = .99
                history[:, :1+int(on), 0] = 0.
                rows = dict(alternatives(Layout(1, 0), inputs, case, (history, actual),
                                         p, .25, [.05]))
                key = ("on" if on else "off")+"_"+("two" if available else "one")
                self.assertEqual(conditional[key], rows[.05]["joint"].sum())

    def test_fixture_parallel_replay(self):
        with patch.dict(PLAN7, confirmation_seed=197, stress_seed=198,
                        confirmation_n=63, stress_n=85, block=40):
            serial = run()
            with ThreadPoolExecutor(max_workers=3) as pool:
                self.assertEqual(serial, run(pool.map))
            self.assertFalse(serial["replace"])
