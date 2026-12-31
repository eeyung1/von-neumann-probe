"""End-to-end checks for synthetic mission accounting and causality."""
from decimal import Decimal as D
import unittest

from simulator.v5.mission import Case, Failure, Mission


def run(policy="P6", hardware="C", **kwargs):
    return Mission(policy, hardware, Case(**kwargs), trace=False).run()


class MissionTests(unittest.TestCase):
    def test_full_tree_and_boundaries(self):
        for hardware in "ABC":
            result = run(hardware=hardware)
            self.assertEqual(result["K"], 64)
            self.assertTrue(result["J"])
            self.assertEqual(result["elapsed_h"], 14400)
            self.assertEqual(result["assigned_kits"], 126)
            self.assertEqual(result["reserved_kit_kg"], D(".02"))
        self.assertEqual(run()["energy_kwh"], 126 * D("18838.46"))
        self.assertEqual(run("P2", failures={1: Failure(0)})["K"], 32)
        self.assertEqual(run("P2", failures={4: Failure(1200)})["K"], 48)

    def test_restricted_paths(self):
        for cap in (2, 4, 8):
            row = run(failures={3: Failure()}, caps=(cap,))
            self.assertEqual(row["capacity"], cap)
            self.assertEqual(row["K"], 48 + cap)
            self.assertTrue(row["J"])
        row = run("P4", failures={3: Failure(1)})
        self.assertEqual(row["K"], 64)
        self.assertEqual(row["capacity"], 16)

    def test_transfer_arrives_before_repair(self):
        case = Case(failures={4: Failure()})
        r = Mission("P6", "C", case).run()
        self.assertEqual(r["action"], "sibling_transfer_partial")
        self.assertEqual(r["K"], 56)
        self.assertEqual(r["energy_kwh"], 111 * D("18838.46") + 216)
        decision, action = [x for x in r["events"] if x["event"] in ("detect", "intervene")]
        self.assertEqual(action["time_h"] - decision["time_h"], 2)
        self.assertEqual(decision["transit_kg"], {"kit": D(".01")})
        self.assertFalse(action["transit_kg"])
        self.assertEqual(decision["transfer_id"], action["transfer_id"])
        self.assertEqual(decision["donor_before"]["energy_kwh"]
                         - decision["donor_after"]["energy_kwh"], 1)
        self.assertEqual(decision["kw"], D(".5"))
        with self.assertRaises(ValueError):
            Case(transit=0, dispatch_kwh=1)
        self.assertFalse(any("defective" in x for x in r["events"]))
        self.assertEqual(run("P5", failures=case.failures, loss=1)["K"], 48)

    def test_decline_and_failed_intervention_consume_opportunity(self):
        for kwargs in (dict(recovery_ok=False), dict(recovery_verified=False),
                       dict(kit_slots=(5,))):
            row = run(failures={5: Failure(), 3: Failure()}, **kwargs)
            self.assertEqual(row["K"], 32)
            self.assertEqual(row["capacity"], 0)
            self.assertFalse(row["B"])
        self.assertFalse(run(failures={1: Failure(), 5: Failure()})["attempted"])
        row = run(failures={5: Failure(), 3: Failure()})
        self.assertIn(3, row["released"])
        self.assertNotIn(5, row["released"])

    def test_exposure_and_expiry(self):
        for delay in (None, 24):
            row = run(failures={3: Failure(1188, delay)})
            self.assertTrue(row["eligible"])
            self.assertFalse(row["detected"])
            self.assertEqual(row["expired"], [3])
        self.assertEqual(run(outage=3)["K"], 0)
        self.assertEqual(run(outage=1)["energy_kwh"], 0)
        self.assertEqual(run(missing_reference=(3,))["K"], 48)

    def test_hidden_truth_and_conformance_are_distinct(self):
        for slot in (3, 63):
            row = run(defects=(slot,), bad_reference=(slot,))
            self.assertEqual(row["K"], 64 - int(slot == 63))
            self.assertTrue(row["B"])
            self.assertFalse(row["J"])
        self.assertFalse(run(defects=(3,))["B"])
        self.assertTrue(run(false_rejects=(63,))["J"])
