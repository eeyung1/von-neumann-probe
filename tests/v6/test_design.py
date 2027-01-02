import unittest

from simulator.v6.design import Design, designs, EFFORT, LIMIT_H, YIELDS, anchors


class DesignTests(unittest.TestCase):
    def test_common_envelope(self):
        choices = list(designs())
        self.assertEqual(len({d.name for d in choices}), 56)
        for d in choices:
            self.assertEqual(sum(d.slots), 126)
            self.assertAlmostEqual(d.window * d.shifts, LIMIT_H)
            self.assertLessEqual(d.hours, d.window)
            effort = anchors.reserved_effort(tuple(1-x for x in d.losses()))
            self.assertAlmostEqual(effort + d.debit, EFFORT, places=9)

    def test_unpriced_binary_yields_and_exact_anchor(self):
        d = Design("binary", 3, False, "none")
        ys = tuple(1-x for x in d.losses())
        for observed, expected in zip(ys, YIELDS, strict=True):
            self.assertAlmostEqual(observed, expected, 14)
        self.assertAlmostEqual(anchors.slot_nominal_probability(ys), .9963031858198806, 12)

    def test_third_child_is_charged(self):
        d = Design("three", 5, True, "pool")
        self.assertEqual(d.slots[-1], 61)
        self.assertEqual(d.shifts, 13)
        self.assertLess(d.window, 1200)
        self.assertEqual(d.units, 2)
        self.assertEqual(d.hours, 1082)
        self.assertAlmostEqual(d.energy, 18858.46)
        with self.assertRaises(ValueError):
            Design("three", 4, False, "none")
