"""Cross-check the original LP, geometric reduction and exact-support enumeration."""
from fractions import Fraction as F
import json
import unittest

import numpy as np

from research.v6.phase10.audit import paired
from research.v6.phase10.audit.polytope import (DESIGN, MODES, OUTAGES, STATES,
                                                 distributions, score)
from research.v6.phase10.screen import lower_bound
from research.v6.phase10.verify_evidence import minimum, read


class MathReview(unittest.TestCase):
    def test_all_confirmation_surfaces(self):
        data = read("confirmation-results.json")
        self.assertEqual(tuple(data["candidate"]), DESIGN)
        for label, p in OUTAGES.items():
            row = data["scenarios"][label]
            for field in ("lower", "rate", "upper"):
                x = {k: v[field] for k, v in row["conditional"].items()}
                expected = row["mission"][field]
                for result in (score(x, p), lower_bound(p, x, *DESIGN), minimum(x, p, *DESIGN)):
                    self.assertAlmostEqual(result, expected, delta=1e-12)

    def test_vertex_constraints(self):
        for p, count in ((0., 4), (.15, 16), (.4, 16)):
            vertices = distributions(p, .01)
            self.assertEqual(len(vertices), count)
            for point in vertices:
                self.assertGreaterEqual(min(point), 0)
                self.assertEqual(sum(point), 1)
                def mass(i):
                    return sum(x for state, x in zip(STATES, point) if state[i])
                self.assertEqual(mass(1), F(str(p)))
                self.assertEqual(mass(2), F(1, 100))
                self.assertLessEqual(mass(0), F(1, 50))
                self.assertGreaterEqual(point[6]+point[7], mass(0)*mass(1))

    def test_boundaries_and_reversed_service_order(self):
        # The full enumeration does not require mixed to outperform one.
        for p in (0., .15, .4):
            for design in ((0., 1., .003), (.01, 0., .003), (.01, 1., 0.), (1., 1., .98)):
                for x in (dict(zip(MODES, (.97, .92, .93, .91))),
                          dict(zip(MODES, (.83, .96, .71, .3)))):
                    self.assertAlmostEqual(score(x, p, design), lower_bound(p, x, *design),
                                           delta=1e-12)

    def test_joint_power_certificate(self):
        record = json.loads((paired.HERE/"pilot-histogram.json").read_text())
        _, bits, prob = paired.load_pilot(record)
        saved = json.loads((paired.HERE/"paired-results.json").read_text())
        self.assertEqual(saved["masks"], len(bits))
        self.assertAlmostEqual(paired.conservative(prob)["joint_lower"], .9006573568067212)
        cert = paired.paired_bracket(bits, prob)
        self.assertEqual(cert["expensive_threshold"], 1903193)
        self.assertGreater(cert["lower"], .99981)
        self.assertLess(cert["upper"]-cert["lower"], 1.61e-7)
        for key in cert:
            self.assertAlmostEqual(cert[key], saved["paired_bracket"][key], delta=1e-12)
        self.assertLess(saved["joint_pass"]["lo"], cert["lower"])
        self.assertGreater(saved["joint_pass"]["hi"], cert["upper"])
        bits[0, -1] ^= 1
        with self.assertRaisesRegex(ValueError, "differ"):
            paired.paired_bracket(bits, prob)

    def test_bad_histogram_and_endpoints(self):
        record = json.loads((paired.HERE/"pilot-histogram.json").read_text())
        record["counts"][0][1] -= 1
        record["counts"][1][1] += 1
        with self.assertRaisesRegex(ValueError, "20 Phase 9"):
            paired.load_pilot(record)
        self.assertEqual(paired.lower(0), 0.)
        self.assertGreater(paired.lower(paired.N), .99)
        # A perfectly paired synthetic batch with a known common factor.
        self.assertAlmostEqual(paired.minima(np.ones((1, 20)))[0, 4], .998806130358)
