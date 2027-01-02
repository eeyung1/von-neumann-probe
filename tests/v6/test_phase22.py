import unittest

import numpy as np

from research.v6.phase22.study import PLAN, TAIL, block, draws, inputs_for, manifest
from simulator.v6.phase22.retry import (EFFORT, LIMIT_H, MODES, POLICY, allocation, anchors,
                                        binary, interventions, ledger, replacement, request)


class Retry(unittest.TestCase):
    def test_plan_and_budget(self):
        self.assertEqual((PLAN["seed"], PLAN["n"], PLAN["block"]), (62201, 1000000, 2500))
        self.assertEqual(TAIL, .05/15840)
        self.assertEqual(len(manifest()), 64)
        _, paid, _ = allocation(True, *POLICY)
        terminal, effort, total, finish = ledger(1.)
        self.assertEqual(sum(map(len, paid[:-1]))+1+len(terminal), 126)
        self.assertAlmostEqual(total, EFFORT)
        self.assertAlmostEqual(np.log(terminal/paid[5][:-1]).sum()/anchors.BETA, effort)
        self.assertAlmostEqual(np.log(paid[5][-1]/.0005)/anchors.BETA, effort)
        self.assertAlmostEqual(finish, 14321.884615384615)
        self.assertLess(finish, LIMIT_H)
        self.assertTrue(np.all(ledger(1.15)[0] < .02))
        with self.assertRaises(ValueError):
            ledger(1.5)

    def test_one_failed_release_only(self):
        active = np.ones((5, 4), bool)
        active[3, 2] = False
        released = active.copy()
        released[1, 2] = released[4, 0] = False
        released[2, :2] = False
        fire, cols = request(active, released, np.arange(5) == 4)
        np.testing.assert_array_equal(fire, [False, True, False, False, False])
        self.assertEqual(cols[1], 2)

    def test_shared_environment(self):
        inputs, _ = inputs_for(62200, "nominal", 0, 100)
        data = inputs[0]
        for g in (1, 2):
            alt = replacement(data, g)
            self.assertIs(alt.gens[g].reference, data.gens[g].reference)
            self.assertIs(alt.gens[g].multiplier, data.gens[g].multiplier)
            self.assertIs(alt.third_open, data.third_open)
            np.testing.assert_array_equal(alt.gens[g].build[:, 0], data.gens[5].build[:, -1])
            np.testing.assert_array_equal(alt.gens[g].votes[:, :, 0], data.gens[5].votes[:, :, -1])
            np.testing.assert_array_equal(alt.inherit[g][:, 0], data.inherit[5][:, -1])

    def test_trigger_and_exhaustion(self):
        n = 7
        inputs, case = inputs_for(62200, "nominal", 0, n)
        data = inputs[0]
        for g, gen in enumerate(data.gens):
            gen.build.fill(1)
            gen.defect.fill(False)
            gen.power.fill(False)
            gen.votes.fill(1)
            data.third_error[g].fill(False)
        data.gens[1].build[[0, 1, 2, 3, 6], 0] = 0.
        data.gens[1].build[2, 1] = 0.
        data.gens[2].build[[0, 1, 4], 0] = 0.
        data.gens[5].build[1, -1] = 0.
        data.gens[1].power[3] = True
        data.gens[0].build[6, 0] = 0.
        events = draws(62200, 0, n)
        for e in events:
            e.retention.fill(0.)
            e.commissioning.fill(0.)
        used, ok, result = binary(inputs, case, events, np.zeros((2, n, 2)), (1,)*4, PLAN["penalties"])
        np.testing.assert_array_equal(used, [2, 2, 0, 0, 3, 0, 0])
        np.testing.assert_array_equal(ok, [True, False, False, False, True, False, False])
        self.assertTrue(result["planned"][4].all())
        self.assertFalse(result["planned"][1].any())

    def test_filtered_replay(self):
        n = 1000
        inputs, case = inputs_for(62200, "degraded", 1, n)
        args = (inputs, case, draws(62200, 1, n),
                np.random.default_rng([62200, 1, 14]).random((2, n, 2)),
                PLAN["profiles"], PLAN["penalties"])
        for quick, full in zip(interventions(*args), interventions(*args, filter_rows=False), strict=True):
            for i in (1, 2):
                np.testing.assert_array_equal(quick[i], full[i])
            for price in PLAN["penalties"]:
                np.testing.assert_array_equal(quick[3][price], full[3][price])

    def test_trace_and_counts(self):
        _, rows, changes, trace = block(("expensive", 0, 62200, 500))
        self.assertEqual(len(trace), 500*54)
        self.assertEqual(len(rows), 36*11)
        for (policy, name, price), (_, _, win, lost) in changes.items():
            diff = rows[policy, name, price, "none"]-rows["control", name, price, "none"]
            self.assertEqual(len(diff), len(MODES))
            self.assertEqual(diff[0], win-lost)
