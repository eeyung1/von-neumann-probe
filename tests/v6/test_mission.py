import unittest
from importlib.util import find_spec

from simulator.v6.design import Design, FAB_H

if not (find_spec("numpy") and find_spec("scipy")):
    raise unittest.SkipTest("install research/v6/requirements.txt")

import numpy as np
from simulator.v6.mission import claim, draw, evaluate, factor, gates


class MissionTests(unittest.TestCase):
    def setUp(self):
        self.binary = Design("binary", 5, False, "pool")
        self.three = Design("three", 5, True, "pool")
        self.gens = draw(1, 0, 1, "shared")
        for gen in self.gens:
            gen.power.fill(False)
            gen.depot.fill(False)
            gen.reference.fill(False)
            gen.multiplier.fill(1)
            gen.build.fill(.8)
            gen.votes.fill(.8)
            gen.defect.fill(False)
            for a, x in zip(gen.repair, (100, 0, 4, 1, .1)):
                a.fill(x)

    def test_loss_of_early_branch(self):
        self.gens[0].build[0, 0] = 0
        self.gens[0].depot.fill(True)
        self.assertFalse(evaluate(self.binary, self.gens)[0][0])
        self.assertTrue(evaluate(self.three, self.gens)[0][0])
        self.gens[0].build.fill(.8)
        self.gens[1].build[0, 0] = 0
        self.gens[1].depot.fill(True)
        self.assertFalse(evaluate(self.binary, self.gens)[0][0])
        self.assertTrue(evaluate(self.three, self.gens)[0][0])

    def test_shared_reference_and_false_release(self):
        gen = self.gens[0]
        gen.defect[0, 0] = gen.reference[0, 0] = True
        self.assertTrue(gates(gen, 5, False)[0, 0])
        self.assertFalse(gates(gen, 5, True)[0, 0])
        self.assertEqual(evaluate(self.binary, self.gens)[1]["bad"], 1)
        self.assertTrue(evaluate(self.three, self.gens)[0][0])
        gen.reference[0, 1] = True
        self.assertFalse(evaluate(self.three, self.gens)[0][0])

    def test_no_foreknowledge_or_refund(self):
        gen = self.gens[1]
        gen.build[0, [0, 2]] = 0
        gen.repair[-1][0, 2] = .99
        gen.repair[0][0, 2] -= 1  # Later slot number reports first.
        d = Design("binary", 5, False, "g2")
        c = evaluate(d, self.gens)[1]
        self.assertEqual((c["attempts"], c["restored"], c["stock"]), (1, 0, 1))
        gen.repair[0][0, 2] += 1  # Exact tie goes to slot 0.
        self.assertEqual(evaluate(d, self.gens)[1]["restored"], 1)

    def test_queue_and_shift_limit(self):
        gen = self.gens[1]
        gen.build[0, [0, 2]] = 0
        gen.repair[2].fill(10)
        c = evaluate(self.three, self.gens)[1]
        self.assertEqual((c["queued"], c["time"], c["restored"]), (1, 1, 1))
        self.assertEqual(evaluate(self.binary, self.gens)[1]["restored"], 2)

    def test_salvage_and_cross_generation_units(self):
        self.assertEqual(claim(self.binary, FAB_H, 0, 3, 0, 0, 2), "stock")
        self.assertEqual(claim(self.binary, FAB_H, 0, 3, .5, 0, 2), 2)
        self.gens[0].build.fill(0)
        self.gens[1].build[0, 1] = 0
        c = evaluate(self.binary, self.gens)[1]
        self.assertEqual((c["spent"], c["claims"], c["stock"]), (2, 3, 1))
        split = Design("binary", 5, False, "split")
        self.assertEqual(evaluate(split, self.gens)[1]["restored"], 2)
        self.gens[1].build[0, 1:3] = [.8, 0]  # Second parent was lost.
        self.assertEqual(evaluate(split, self.gens)[1]["restored"], 1)

    def test_power_and_matrix(self):
        self.gens[2].power.fill(True)
        c = evaluate(self.binary, self.gens)[1]
        self.assertEqual((c["power"], c["joint"]), (1, 0))
        for invalid in (np.eye(3), np.ones((5, 5)), np.eye(5)*2):
            with self.assertRaises(ValueError):
                factor(invalid)

    def test_paired_draws_and_accounting(self):
        for regime in ("shared", "independent"):
            a = draw(25, 1, 500, regime)
            b = draw(25, 1, 500, regime)
            np.testing.assert_array_equal(a[0].build, b[0].build)
            for d in (self.binary, self.three):
                c = evaluate(d, a)[1]
                self.assertEqual(c["claims"], sum(c[k] for k in ("attempts", "stock", "time", "depot")))
                self.assertLessEqual(c["spent"], 500*d.units)
