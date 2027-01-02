from importlib.util import find_spec
import unittest
from unittest.mock import patch

if not (find_spec("numpy") and find_spec("scipy")):
    raise unittest.SkipTest("install research/v6/requirements.txt")

from simulator.v6.study import Design, PLAN, choose, run, sample


class StudyTests(unittest.TestCase):
    def test_maximin_and_ties(self):
        a, b, c = [Design("binary", 3, False, r) for r in ["g2", "none", "g1"]]
        scores = {r: {d.name: {"joint": x} for d, x in zip((a, b, c), row)}
                  for r, row in zip(PLAN["regimes"], [(92, 100, 93), (92, 90, 92)])}
        self.assertEqual(choose([a, b, c], scores, 100), (c, 92))
        scores["shared"][b.name]["joint"] = 92
        self.assertEqual(choose([c, b, a], scores, 100), (b, 92))

    def test_same_design_and_partial_block(self):
        a = Design("binary", 5, False, "none")
        with patch.dict(PLAN, block=13):
            scores, pairs = sample([a, a], 7, 15, (a, a))
        for r in PLAN["regimes"]:
            self.assertEqual(pairs[r], (0, 0))
            self.assertEqual(scores[r][a.name]["rate"], scores[r][a.name]["joint"]/15)

    def test_distinct_seeds_and_replay(self):
        with patch.dict(PLAN, check_seed=PLAN["training_seed"]):
            with self.assertRaises(ValueError):
                run()
        with patch.dict(PLAN, training_n=50, check_n=100):
            first = run()
            self.assertEqual(first, run())
            for r in PLAN["regimes"]:
                p = first["paired_check"][r]
                self.assertEqual(p["wins"]+p["losses"]+p["ties"], 100)
                self.assertLessEqual(p["lower_difference"], p["difference"])
                self.assertEqual(set(first["check"][r]), {first["comparator"], first["selected"]})
