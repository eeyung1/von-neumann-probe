import unittest
from unittest.mock import patch

import numpy as np

from research.v6.phase20.study import (FRACTIONS, LABELS, MODES, PLAN, TAIL, draws,
                                       inputs_for, verify_lock)
from simulator.v6.phase19 import engine
from simulator.v6.phase20.response import adjusted, affected, losses, paired, simulate


class ResponseTests(unittest.TestCase):
    def test_plan(self):
        self.assertEqual((PLAN["seed"], PLAN["n"], PLAN["block"]), (62001, 2000000, 2500))
        self.assertEqual(TAIL, .05/3080)
        self.assertEqual(len(verify_lock()), 64)

    def test_fixed_cost(self):
        for binary in (True, False):
            _, old, _ = engine.allocation(binary, 0, False)
            _, target, _ = engine.allocation(binary, 4, False)
            for r in FRACTIONS:
                x = losses(binary, r)
                for g in range(4):
                    np.testing.assert_allclose(np.log(old[g]/x[g]), r*np.log(old[g]/target[g]))
                for g in (4, 5):
                    np.testing.assert_array_equal(x[g], target[g])
                self.assertTrue(np.all(x[5] > old[5]))
        for bad in (-.1, 1.1, np.nan):
            with self.assertRaises(ValueError):
                losses(True, bad)

    def test_uniforms_and_founder_switch(self):
        inputs, _ = inputs_for(62000, "degraded", 0, 100)
        gen = inputs[0].gens[0]
        gen.multiplier[0] = 1.
        gen.build[0, 0] = .00075
        self.assertTrue(affected(inputs[0])[0])
        for binary in (True, False):
            for r in FRACTIONS:
                alt = adjusted(inputs, binary, r)[0]
                for g, threshold in enumerate(losses(binary, r)[:4]):
                    x = inputs[0].gens[g]
                    scale = x.multiplier[:, None]
                    expected = x.build[:, :len(threshold)] >= scale*threshold
                    actual = alt.gens[g].build[:, :len(threshold)] >= scale*losses(binary, 1)[g]
                    np.testing.assert_array_equal(actual, expected)
        self.assertEqual(gen.build[0, 0], .00075)

    def test_against_full_direct_thresholds(self):
        # Independent implementation for tests only. Change the loss arrays in
        # the original path and rerun every row, including unaffected missions.
        n = 1000
        original = engine.allocation
        for i, s in enumerate(LABELS):
            inputs, case = inputs_for(62000, s, i, n)
            args = (inputs, case, draws(62000, i, n),
                    np.random.default_rng([62000, i, 14]).random((2, n, 2)),
                    np.arange(n)%5+1, "both" if s == "expensive" else "original")
            for r, bits in paired(*args, PLAN["sensitivity"]):
                def direct(binary, through, local):
                    d, _, ledger = original(binary, through, local)
                    return d, losses(binary, r), ledger

                with patch.object(engine, "allocation", direct):
                    expected = np.stack([np.column_stack([x[m] for m in MODES]) for _, x, _ in
                                         engine.evaluate(*args, (4, False))], axis=1)
                np.testing.assert_array_equal(bits, expected)
                if r == 1:
                    np.testing.assert_array_equal(bits, simulate(*args, r))
