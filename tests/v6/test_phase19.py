import json
import unittest

import numpy as np

from research.v6.phase10.audit.polytope import OUTAGES, score
from research.v6.phase19.audit import verify
from research.v6.phase19.grid import COUNTS, DIR, OLD, PLAN, grid, projection
from simulator.v6.adaptive import budget
from simulator.v6.design import EFFORT, anchors
from simulator.v6.phase11.study import inputs_for, draws
from simulator.v6.phase15.engine import matched, provision
from simulator.v6.phase19.engine import MODES, allocation, evaluate


class Design(unittest.TestCase):
    def test_effort_preserved(self):
        for through in (0, 2, 3, 4):
            for local in (False, True):
                pair = []
                for binary in (True, False):
                    policy, _ = provision(2)
                    d, x, ledger = allocation(binary, through, local)
                    prior = budget(policy, binary)[1]
                    self.assertAlmostEqual(ledger["total"], EFFORT, places=10)
                    self.assertEqual(ledger["module_kwh"], 260+.5*local)
                    self.assertEqual(sum(map(len, x)), 126)
                    self.assertLessEqual(max(np.concatenate(x)), 1-anchors.BASELINE_YIELD)
                    for g in range(through):
                        np.testing.assert_allclose(x[g], 1-anchors.PROTECTED_YIELD)
                    for g in range(through, 5):
                        np.testing.assert_array_equal(x[g], prior[g])
                    self.assertAlmostEqual(np.log(x[-1]/prior[-1]).sum(), ledger["from_g6"])
                    self.assertAlmostEqual(d.mass, 97.7)
                    pair.append(x[0][:2])
                np.testing.assert_array_equal(*pair)

    def test_frozen_path_parity(self):
        n = 1000
        for i, s in enumerate(OUTAGES):
            inputs, case = inputs_for(61900, s, i, n)
            args = (inputs, case, draws(61900, i, n),
                    np.random.default_rng([61900, i, 14]).random((2, n, 2)), np.arange(n)%5+1)
            carrier = "both" if s == "expensive" else "original"
            old = matched(*args, [carrier])
            new = evaluate(*args, carrier, (0, False))
            for (_, h, previous, _, energy), (t, current, peak) in zip(old, new, strict=True):
                self.assertEqual((h, energy), (t, peak))
                for m in MODES:
                    np.testing.assert_array_equal(previous[m], current[m])

    def test_local_start_limits(self):
        for p in set(OUTAGES.values()):
            for design in OLD["clearance"].values():
                x = dict(zip(MODES, (.95, .92, .94, .93), strict=True))
                prior = score(x, p, tuple(design))
                for coverage in PLAN["coverage"]:
                    vertices = projection(p, tuple(design), coverage)
                    value = min(sum(w[m]*x[m] for m in MODES) for w in vertices)
                    if coverage == 0:
                        self.assertAlmostEqual(prior, value)
                    self.assertGreaterEqual(value+1e-12, prior)
                    prior = value
        # Full command coverage cannot remove faults in either module.
        weights = projection(.15, (.05, .1, .02), 1.)
        self.assertAlmostEqual(1-min(sum(w.values()) for w in weights), .02*(1-.96**2))
        with self.assertRaises(ValueError):
            projection(.15, (.05, .1, .02), 1.01)

    def test_selection(self):
        pilot = json.loads((DIR/"pilot.json").read_text())
        scores = np.array(list(pilot["counts"].values()))[:, :, 0].min(axis=0)
        self.assertEqual((0, 2, 3, 4)[scores.argmax()], PLAN["rules"]["local"][0])


class Results(unittest.TestCase):
    def test_grid(self):
        data = json.loads(COUNTS.read_text())
        self.assertEqual(verify(data), 1050)
        self.assertEqual(len(set(data["trace"].values())), 5)
        self.assertEqual(len([row for row in grid(data) if row[4] == .5]), 210)

    def test_stress_comparison(self):
        data = json.loads(COUNTS.read_text())
        by_rule = {}
        for s, rule, w, c, coverage, result in grid(data):
            by_rule.setdefault((rule, coverage), {})[s, w, c] = result
        control = by_rule["control", 0]
        self.assertEqual(len(control), 210)
        self.assertEqual(sum(x["status"] == "pass" for x in control.values()), 172)
        for key in (("production", 0), ("local", 0), ("local", .5), ("local", 1)):
            rows = by_rule[key]
            self.assertEqual(rows.keys(), control.keys())
            for case, result in rows.items():
                self.assertGreaterEqual(result["lower"], .95)
                self.assertGreater(result["lower"], control[case]["upper"])
        rows = by_rule["local", PLAN["primary_coverage"]]
        self.assertAlmostEqual(min(x["lower"] for x in rows.values()), .9536804174, places=9)
