"""Tests for source duty, installed capacity and combined common loss."""
import json
from math import comb
import unittest

from benchmarks.__main__ import compare
from research.v6.phase10.isolation.shared import (
    RESULT, blackout, boundary, delivery, joint, modular, report)
from research.v6.phase10.isolation.supply import dispatch


class SharedSource(unittest.TestCase):
    def test_replacement_and_recharge(self):
        d = delivery()
        self.assertEqual(d["new_start_gap_kwh"], 0.)
        self.assertEqual(d["spare_kwh_in_start"], 15.)
        self.assertAlmostEqual(d["idle_time_h"]*22.5, d["old_gap_kwh"])
        self.assertAlmostEqual(6*2.5+(d["hypothetical_recharge_h"]-6)*12.5,
                               d["old_gap_kwh"])

    def test_modular_tail(self):
        for kw, needed in ((1, 23), (2, 12)):
            for n in (2, needed, needed+1, needed+2, needed+3):
                bank = modular(kw, n, .01)
                self.assertEqual(bank["required_online"], needed)
                expected = sum(comb(n, k)*.99**k*.01**(n-k) for k in range(min(needed, n+1)))
                self.assertAlmostEqual(bank["insufficient"], expected, places=13)
        self.assertEqual(modular(2, 12, 0.)["insufficient"], 0.)
        self.assertEqual(modular(2, 12, 1.)["insufficient"], 1.)
        for args in ((0, 1, .1), (2, -1, 0.), (1, 3, 2.)):
            with self.assertRaises(ValueError):
                modular(*args)

    def test_combined_failure_limits(self):
        rows = joint()
        self.assertIsNone(rows[-1]["additional_all_clearance_limits"])
        self.assertEqual(boundary(.95)["arbitrary"], 0.)
        for row in rows[:-1]:
            floor = min(row["lower"].values())
            for key, b in row["additional_all_clearance_limits"].items():
                independent = key == "independent"
                self.assertAlmostEqual(blackout(floor, b, independent=independent), .95)
                self.assertLess(blackout(floor, b+1e-8, independent=independent), .95)
        self.assertEqual(blackout(.7, .9, independent=False), 0.)
        with self.assertRaises(ValueError):
            blackout(.99, -.01, independent=True)

    def test_storage_and_regression(self):
        data = report()
        compare(data, json.loads(RESULT.read_text()))
        self.assertAlmostEqual(data["two_2kw_units"]["storage_if_all_online_kwh"], 520-46*3.6)
        for row in data["storage"]:
            n = row["min_2kw_units"]
            b = row["kwh_per_path"]
            self.assertEqual(row["cells_additional_total_kg"], 100+4*b)
            self.assertLess(dispatch(n*1.8, b)["full_shortfall_kwh"], 1e-10)
            self.assertGreater(dispatch((n-1)*1.8, b)["full_shortfall_kwh"], 0.)
        for kw, expected in ((1, 26), (2, 14)):
            first = min(m["installed"] for m in data["modular_examples"]
                        if m["unit_kw"] == kw and m["conservative_floor"] >= .95)
            self.assertEqual(first, expected)
