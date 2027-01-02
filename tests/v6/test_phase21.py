import unittest
from unittest.mock import patch

import numpy as np

from research.v6.phase21.study import ARMS, PLAN, TAIL, block, draws, inputs_for, manifest
from simulator.v6.phase19 import engine
from simulator.v6.phase21.response import MODES, paired, thresholds


class GenerationResponse(unittest.TestCase):
    def test_sampling(self):
        self.assertEqual((PLAN["seed"], PLAN["n"], PLAN["block"]), (62101, 1000000, 2500))
        self.assertEqual(len(manifest()), 64)
        self.assertEqual(TAIL, .05/5280)
        _, rows, trace = block(("degraded", 0, 62100, 100))
        self.assertEqual(len(trace), 1800)
        self.assertEqual(len(rows), 12*11)
        for (_, _, k), values in rows.items():
            self.assertTrue(np.all(values <= (100 if k == "none" else 20)))

    def test_loss_curves(self):
        for binary in (True, False):
            old = engine.allocation(binary, 0, False)[1]
            _, paid, ledger = engine.allocation(binary, 4, False)
            self.assertAlmostEqual(ledger["total"], engine.EFFORT)
            for name, price in ARMS:
                profile = tuple(PLAN["profiles"][name])
                self.assertEqual(sum(profile), 4 if name == "full" else 3)
                q = PLAN["penalties"][price]
                x = thresholds(binary, profile, q)
                for g, r in enumerate((*profile, 1, q)):
                    np.testing.assert_allclose(np.log(x[g]/old[g]), r*np.log(paid[g]/old[g]))
                    self.assertFalse(x[g].flags.writeable)
                self.assertTrue(np.all(x[5] <= .02))
                np.testing.assert_array_equal(x[4], old[4])
        for r, q in [((1,)*3, 1), ((-1,)*4, 1), ((1,)*4, 1.2), ((1,)*4, np.nan)]:
            with self.assertRaises(ValueError):
                thresholds(True, r, q)

    def test_direct_replay(self):
        original = engine.allocation
        n = 500
        for i, s in enumerate(("degraded", "expensive")):
            inputs, case = inputs_for(62100, s, i, n)
            data = inputs[0]
            founder = data.gens[0]
            founder.build[:, :2] = 1.
            founder.build[:80, 0] = .00075
            founder.power[:80] = False
            founder.multiplier[:80] = 1.
            initial = [g.build.copy() for g in data.gens]
            args = (inputs, case, draws(62100, i, n),
                    np.random.default_rng([62100, i, 14]).random((2, n, 2)),
                    np.arange(n)%5+1, "original" if i == 0 else "both")
            outputs = {}
            for name, price, bits in paired(*args, PLAN["profiles"], PLAN["penalties"]):
                def direct(binary, through, local):
                    d, _, ledger = original(binary, through, local)
                    x = thresholds(binary, tuple(PLAN["profiles"][name]), PLAN["penalties"][price])
                    return d, x, ledger

                with patch.object(engine, "allocation", direct):
                    expected = np.stack([np.column_stack([x[m] for m in MODES]) for _, x, _ in
                                         engine.evaluate(*args, (4, False))], axis=1)
                np.testing.assert_array_equal(bits, expected)
                outputs[name, price] = bits
            self.assertEqual(set(outputs), set(ARMS))
            self.assertTrue(np.any(outputs["full", "planned"] != outputs["miss_G1", "planned"]))
            for gen, u in zip(data.gens, initial, strict=True):
                np.testing.assert_array_equal(gen.build, u)
