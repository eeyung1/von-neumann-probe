"""Protocol checks on synthetic events and a separate smoke stream."""
import unittest
from itertools import product

import numpy as np

from research.v6.phase17.confirm import MODES, PLAN, block, shocks, trace, verify
from simulator.v6.phase11.study import inputs_for, draws
from simulator.v6.phase14.engine import path, startups
from simulator.v6.phase15.engine import ARM, flexible


class Confirmation(unittest.TestCase):
    def test_manifest(self):
        self.assertEqual(len(verify()), 64)

    def test_exhaustive_history(self):
        rows = list(product((False, True), repeat=5))
        hits = np.array(rows)
        count, first, reset = shocks(hits, np.zeros(len(rows)))
        self.assertEqual(reset.sum(), 5)
        self.assertFalse(shocks(hits, np.full(len(rows), .99))[2].any())
        for i, row in enumerate(rows):
            self.assertEqual(count[i], sum(row))
            if any(row):
                self.assertEqual(first[i], row.index(True)+1)
            self.assertEqual(reset[i], sum(row) == 1)

    def test_encoding(self):
        hits = np.array([[1, 0, 0, 0, 1], [0, 0, 1, 0, 0]], bool)
        ok = np.array([[0, 0, 0, 0], [1, 0, 1, 1]], bool)
        self.assertEqual(trace(hits, np.array([False, True]), ok), bytes([17, 0, 0, 4, 1, 13]))

    def test_direct_reference(self):
        seed, n = 61700, 2500
        self.assertNotEqual(seed, PLAN["seed"])
        for i, label in enumerate(("degraded", "expensive")):
            _, _, raw, peak = block((label, i, seed, n))
            self.assertLessEqual(peak, 66540)
            inputs, case = inputs_for(seed, label, i, n)
            events = draws(seed, i, n)
            starts = startups(ARM, np.random.default_rng([seed, i, 14]).random((2, n, 2)))
            hits = np.column_stack([event.blackout < .001 for event in events])
            count = hits.sum(axis=1)
            boundary = hits.argmax(axis=1)+1
            restored = (count == 1) & (np.random.default_rng([seed, i, 17]).random(n) < .99)
            first, binary, _ = path(True, inputs, case, ARM, events, starts)
            name = "both" if label == "expensive" else "original"
            # All rows, with per-row downtime, without the optimized subset.
            _, full, _, _ = flexible(inputs, case, events, starts, name, boundary, restored.astype(int))
            ok = np.column_stack([np.where(first.all(axis=1), binary[m], full[m]) for m in MODES])
            ok &= ((count == 0) | restored)[:, None]
            self.assertEqual(raw, trace(hits, restored, ok))
