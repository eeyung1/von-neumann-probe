"""Model invariants, archive reproduction and independently solved intervals."""
import json
import unittest

import numpy as np

from research.v6.phase18.audit import ledger, simple_weights, verify
from research.v6.phase18.sample import COUNTS, LABELS, MODES, PLAN, block
from research.v6.phase18.stress import HISTORIES, RESULTS, distribution, run, weights


class Outages(unittest.TestCase):
    def test_marginals_and_order(self):
        for f in (0., .001, .002, .2):
            for rho in (0., .5, 1., "paired"):
                law = distribution(f, rho)
                self.assertEqual(set(law), set(HISTORIES))
                self.assertAlmostEqual(sum(law.values()), 1.)
                self.assertGreaterEqual(min(law.values()), 0.)
                for g in range(5):
                    self.assertAlmostEqual(sum(p*x[g] for x, p in law.items()), f)
                if rho != "paired":
                    self.assertAlmostEqual(sum(p*x[1]*x[2] for x, p in law.items()),
                                           f*f+rho*f*(1-f))
                z, one = simple_weights(f, rho)
                self.assertAlmostEqual(law[(0,)*5], z)
                for j, mass in enumerate(one):
                    self.assertAlmostEqual(law[tuple(int(i == j) for i in range(5))], mass)

    def test_probability_accounting(self):
        f = .001
        w = weights(f, 0, .99, .25)
        self.assertAlmostEqual(sum(w.values()), (1-f)**5+5*f*(1-f)**4*.99)
        for g in range(1, 6):
            self.assertAlmostEqual(w[f"1h_G{g}"], 3*w[f"20h_G{g}"])
        self.assertAlmostEqual(sum(weights(f, "paired", 1., 0).values()), .9975)
        self.assertAlmostEqual(sum(weights(f, 0, 0., 0).values()), (1-f)**5)
        for args in ((-.1, 0, 0, 0), (.5, "paired", 1, 1), (0, 2, 0, 0), (.1, 0, 1, 2)):
            with self.assertRaises(ValueError):
                weights(*args)

    def test_trace_decoding(self):
        _, cells, raw = block(("expensive", 0))
        bits = np.unpackbits(np.frombuffer(raw, np.uint8).reshape(-1, 2), axis=1, bitorder="little")
        self.assertEqual(len(bits), PLAN["block"])
        np.testing.assert_array_equal(bits[:, :4].sum(axis=0), cells["none"])
        for j, h in enumerate((1, 20), 1):
            for g in range(5):
                np.testing.assert_array_equal(bits[g::5, 4*j:4*j+4].sum(axis=0), cells[f"{h}h_G{g+1}"])

    def test_evidence(self):
        counts, data = json.loads(COUNTS.read_text()), json.loads(RESULTS.read_text())
        self.assertEqual(len(set(counts["trace"].values())), len(LABELS))
        self.assertEqual(len(MODES), 4)
        self.assertEqual(run(counts), data)
        limits = verify(data, counts)
        self.assertLess(limits["perfect_rescue_upper"], .95)
        self.assertAlmostEqual(limits["perfect_rescue_upper"], .949773552, places=8)
        for s in LABELS:
            self.assertEqual(data["fresh"][s]["reference"]["primary"]["status"], "pass")
        x = data["fresh"]["degraded"]
        self.assertEqual(x["reference"]["stress"]["status"], "inconclusive")
        self.assertEqual(x["persistent"]["stress"]["status"], "below")
        self.assertEqual(data["archive"]["degraded"]["combined"]["status"], "below")

    def test_resource_limits(self):
        x = ledger()
        self.assertEqual((x["founder_kg"], x["restart_margin_wh"]), (100., 40))
        self.assertAlmostEqual(x["moved_slot"]["kwh"], 19989.335)
        self.assertEqual(x["min_lines"], 25)
        self.assertEqual(x["one_supply_ceiling"], 8)
        for p, n in x["zero_failure_examples"].items():
            self.assertLessEqual((1-float(p))**n, .05)
            self.assertGreater((1-float(p))**(n-1), .05)
