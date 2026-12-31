"""Synthetic accounting fixtures for the V5.1 core ledger.

Every stock, transfer, loss, power load and hardware number in these fixtures
is a clearly labelled synthetic accounting input.  They test bookkeeping and
refusal boundaries, not physical reliability or measured field behaviour.
"""

import unittest
from decimal import Decimal as D

from simulator.v5 import core


class TopologyTests(unittest.TestCase):
    def test_breadth_first_slots_and_generations(self):
        self.assertEqual([len(core.generation_slots(g)) for g in range(1, 7)],
                         [2, 4, 8, 16, 32, 64])
        for slot in range(1, 127):
            node = core.node_for_slot(slot)
            self.assertEqual(node, slot + 1)
            self.assertEqual(core.slot_for_node(node), slot)
            self.assertEqual(core.generation(slot), node.bit_length() - 1)
            self.assertEqual(core.generation(slot), len(core.ancestors(slot)) + 1)
        self.assertEqual(core.founder_children(), (1, 2))
        self.assertEqual(core.children(1), (3, 4))
        self.assertEqual(core.children(63), ())
        self.assertEqual(core.ancestors(63), (1, 3, 7, 15, 31))
        self.assertEqual(core.ancestors(1), ())
        self.assertIsNone(core.parent_slot(1))
        self.assertEqual(core.parent_slot(3), 1)
        for slot in range(1, 127):
            parent = core.parent_slot(slot)
            if parent is None:
                self.assertIn(slot, core.founder_children())
            else:
                self.assertIn(slot, core.children(parent))

    def test_topology_validation(self):
        for bad in (0, 127, True, "1"):
            with self.assertRaises(ValueError):
                core.node_for_slot(bad)
        with self.assertRaises(ValueError):
            core.slot_for_node(1)
        with self.assertRaises(ValueError):
            core.generation_slots(7)

    def test_ancestry_releases_at_most_once(self):
        ledger = core.AncestryLedger()
        self.assertTrue(ledger.can_release(1))
        self.assertFalse(ledger.can_release(3))
        with self.assertRaises(ValueError):
            ledger.release(3)  # ancestor slot 1 not yet released
        first = ledger.release(1, time=D("10"))
        self.assertEqual(first["node"], 2)
        self.assertEqual(first["generation"], 1)
        self.assertEqual(first["time"], D("10"))
        with self.assertRaises(ValueError):
            ledger.release(1)  # at most one release per slot
        ledger.release(2, time=D("1210"))
        ledger.release(3, time=D("2420"))
        self.assertTrue(ledger.is_released(3))
        self.assertEqual(ledger.release_time(3), D("2420"))
        self.assertFalse(ledger.can_release(3))
        with self.assertRaises(ValueError):
            ledger.release(4, time="-1")
        # Release all 126 slots in breadth-first order.
        for slot in range(4, 127):
            ledger.release(slot)
        self.assertEqual(len(ledger.released_slots()), 126)
        self.assertEqual(ledger.released_slots()[-1], 126)
        with self.assertRaises(ValueError):
            ledger.release(126)


    def test_absolute_windows_and_anachronistic_release(self):
        ledger = core.AncestryLedger()
        ledger.release(1, 1080)
        for when in (100, 2399, 3601):
            with self.assertRaises(ValueError):
                ledger.release(3, when)
        ledger.release(3, 3600)
        self.assertEqual(core.slot_window(126), (13200, 14400))

    def test_ledger_rejects_wrong_or_future_g2_donor(self):
        ledger = core.ResourceLedger()
        ledger.release_stock(3)
        ledger.release_stock(4)
        for donor, target in [(3, 6), (4, 3)]:
            with self.assertRaises(ValueError):
                ledger.create_transfer("invalid", donor, target, energy=1)
        self.assertFalse(ledger.transfers)
        ledger.create_transfer("ok", 3, 4, energy=1)
        ledger.reconcile()


class EventClockTests(unittest.TestCase):
    def test_no_travel_back_through_time_phase_or_node(self):
        clock = core.EventClock()
        clock.schedule(10, 1, 3, "check")
        clock.pop()
        for key in [(9, 2, 5), (10, 0, 4), (10, 1, 2)]:
            with self.assertRaises(ValueError):
                clock.schedule(*key, "stale")
        clock.schedule(10, 1, 3, "second check")
        clock.schedule(10, 2, 1, "new work")
        self.assertEqual(len(list(clock)), 2)

    def test_same_timestamp_phase_and_node_order(self):
        clock = core.EventClock()
        # Inserted in reverse of the required order.
        clock.schedule("100", core.PHASE_ALLOCATION, 1, "allocate")
        clock.schedule("100", core.PHASE_DELIVERY, 5, "check")
        clock.schedule("100", core.PHASE_DELIVERY, 3, "release")
        clock.schedule("100", core.PHASE_CONSUMPTION, 7, "failure")
        clock.schedule("100", core.PHASE_CONSUMPTION, 2, "consume")
        clock.schedule("120", core.PHASE_CONSUMPTION, 1, "later")
        events = list(clock)
        self.assertEqual([(e.time, e.phase, e.node, e.kind) for e in events], [
            (D("100"), core.PHASE_CONSUMPTION, 2, "consume"),
            (D("100"), core.PHASE_CONSUMPTION, 7, "failure"),
            (D("100"), core.PHASE_DELIVERY, 3, "release"),
            (D("100"), core.PHASE_DELIVERY, 5, "check"),
            (D("100"), core.PHASE_ALLOCATION, 1, "allocate"),
            (D("120"), core.PHASE_CONSUMPTION, 1, "later"),
        ])
        self.assertEqual(core.PHASE_ORDER,
                         (core.PHASE_CONSUMPTION, core.PHASE_DELIVERY,
                          core.PHASE_ALLOCATION))

    def test_insertion_tie_break_and_validation(self):
        clock = core.EventClock()
        clock.schedule(1, core.PHASE_DELIVERY, 2, "first")
        clock.schedule(1, core.PHASE_DELIVERY, 2, "second")
        self.assertEqual(clock.peek().kind, "first")
        self.assertEqual(len(clock), 2)
        self.assertEqual(clock.pop().kind, "first")
        self.assertEqual(clock.pop().kind, "second")
        self.assertFalse(clock)
        with self.assertRaises(IndexError):
            clock.pop()
        for args in [(-1, 0, 1, "x"), (0, 3, 1, "x"), (0, 0, 0, "x"),
                     (0, 0, 1, "")]:
            with self.assertRaises(ValueError):
                clock.schedule(*args)


class HardwareAndRepairConstantsTests(unittest.TestCase):
    def test_build_load_and_atomic_overload_refusal(self):
        ledger = core.ResourceLedger()
        ledger.record_build(1, "C")
        self.assertEqual(ledger.power.active_kw("shared", 500), D("18838.46") / 1080)
        before = ledger.balance(2)
        with self.assertRaises(ValueError):
            ledger.record_build(2, "A")
        self.assertEqual(before, ledger.balance(2))
        ledger.record_build(2, "A", workshop="other")
        self.assertEqual(ledger.power.active_kw("shared", 1080), 0)
        ledger.reconcile()

    def test_synthetic_hardware_budgets(self):
        self.assertEqual([core.hardware_budget(d)["cycles"] for d in "ABC"],
                         [7, 3, 5])
        b = core.hardware_budget("C")
        self.assertEqual(b["build_mass_kg"], D("97.50"))
        self.assertEqual(b["build_energy_kwh"], D("18838.46"))
        self.assertEqual(b["mass_left_kg"], D("2.50"))
        self.assertEqual(b["energy_left_kwh"], D("1161.54"))
        self.assertEqual(b["remaining_kwh"], D("86.54"))
        self.assertEqual(b["remaining_hours"], D("38.0"))
        self.assertEqual(core.LATEST_REPAIR_START_HOURS, D("1183.6"))
        self.assertEqual(core.LATEST_FULL_RESTART_HOURS, D("120"))
        with self.assertRaises(ValueError):
            core.hardware_budget("D")
        with self.assertRaises(ValueError):
            core.nominal_energy_left_kwh("0")

    def test_repair_stages_respect_shared_supply(self):
        total_kwh = sum(stage[0] for stage in core.REPAIR_STAGES)
        total_hours = sum(stage[1] for stage in core.REPAIR_STAGES)
        self.assertEqual(total_kwh, core.REPAIR_KWH)
        self.assertEqual(total_hours, core.REPAIR_HOURS)
        self.assertEqual(max(stage[2] for stage in core.REPAIR_STAGES), D("25"))


class ResourceLedgerBasicTests(unittest.TestCase):
    def test_register_consume_and_non_negativity(self):
        ledger = core.ResourceLedger()
        account = ledger.register_slot(1)
        self.assertEqual(account.stock, {"standard": D("100")})
        self.assertEqual(ledger.balance(1)["energy_kwh"], D("20000"))
        ledger.reconcile()
        ledger.consume(1, mass={"standard": 10}, energy=1000, label="synthetic")
        balance = ledger.balance(1)
        self.assertEqual(balance["mass"], {"standard": D("90")})
        self.assertEqual(balance["energy_kwh"], D("19000"))
        self.assertEqual(balance["consumed_mass"], {"standard": D("10")})
        self.assertEqual(balance["consumed_energy_kwh"], D("1000"))
        ledger.reconcile()
        with self.assertRaises(ValueError):
            ledger.consume(1, mass={"standard": -1})
        with self.assertRaises(ValueError):
            ledger.consume(1, energy=-1)
        with self.assertRaises(ValueError):
            ledger.consume(1, mass={"standard": 91})
        with self.assertRaises(ValueError):
            ledger.register_slot(1)
        with self.assertRaises(ValueError):
            ledger.register_slot(2, mass={"standard": 101})
        with self.assertRaises(ValueError):
            ledger.register_slot(2, energy=20001)
        ledger.reconcile()

    def test_zero_stock_donor(self):
        ledger = core.ResourceLedger()
        ledger.register_slot(1)
        ledger.register_slot(2, mass={}, energy=0)
        ledger.release_stock(2)
        with self.assertRaises(ValueError):
            ledger.create_transfer("zero-stock", 2, 1, mass={"standard": 1})
        self.assertEqual(ledger.transfers, {})
        ledger.reconcile()

    def test_incompatible_parts_and_zero_transfer(self):
        ledger = core.ResourceLedger()
        ledger.register_slot(1)
        ledger.set_compatible_materials(1, {"standard"})
        ledger.register_slot(2, mass={"exotic": 50, "standard": 10},
                             energy=1000)
        ledger.release_stock(2)
        with self.assertRaisesRegex(ValueError, "incompatible"):
            ledger.create_transfer("bad-part", 2, 1, mass={"exotic": 1})
        with self.assertRaises(ValueError):
            ledger.create_transfer("empty", 2, 1)
        with self.assertRaises(ValueError):
            ledger.create_transfer("self", 2, 2, mass={"standard": 1})
        with self.assertRaises(ValueError):
            ledger.set_compatible_materials(2, [])
        ledger.reconcile()

    def test_commitments_reserve_donor_stock_first(self):
        ledger = core.ResourceLedger()
        ledger.register_slot(1)
        ledger.register_slot(2, mass={"standard": 30}, energy=6000)
        ledger.release_stock(2)
        with self.assertRaises(ValueError):
            ledger.commit(2, mass={"standard": 31})
        token = ledger.commit(2, mass={"standard": 25}, energy=5000)
        self.assertEqual(ledger.balance(2)["committed_energy_kwh"], D("5000"))
        with self.assertRaises(ValueError):
            ledger.create_transfer("blocked", 2, 1, mass={"standard": 10})
        with self.assertRaises(ValueError):
            ledger.consume(2, mass={"standard": 6})
        ledger.create_transfer("allowed", 2, 1, mass={"standard": 5},
                               energy=1000)
        self.assertEqual(ledger.balance(2)["mass"], {"standard": D("25")})
        ledger.release_commitment(token)
        self.assertEqual(ledger.balance(2)["committed_mass"], {})
        ledger.consume(2, mass={"standard": 5}, energy=1000)
        ledger.reconcile()


class TransferFixtureTests(unittest.TestCase):
    def setUp(self):
        # All fixture inputs below are synthetic accounting values.
        self.ledger = core.ResourceLedger()
        self.ledger.register_slot(1)  # recipient
        self.ledger.register_slot(2)  # donor
        self.ledger.release_stock(2)

    def test_zero_loss_transfer_in_transit_and_conservation(self):
        ledger = self.ledger
        before = ledger.totals()
        transfer = ledger.create_transfer(
            "T1", 2, 1, mass={"standard": 10}, energy=2000, loss_fraction=0)
        self.assertEqual(transfer.status, "in_transit")
        self.assertEqual(ledger.balance(2)["mass"], {"standard": D("90")})
        self.assertEqual(ledger.balance(2)["energy_kwh"], D("18000"))
        self.assertEqual(ledger.balance(1)["mass"], {"standard": D("100")})
        self.assertEqual(ledger.totals()["in_transit_mass"], {"standard": D("10")})
        self.assertEqual(ledger.totals()["in_transit_energy_kwh"], D("2000"))
        self.assertEqual(ledger.balance(2)["outbound_mass_kg"], D("10"))
        self.assertEqual(ledger.balance(2)["outbound_energy_kwh"], D("2000"))
        self.assertEqual(ledger.balance(1)["inbound_mass_kg"], D("10"))
        self.assertEqual(ledger.balance(1)["inbound_energy_kwh"], D("2000"))
        after_create = ledger.totals()
        self.assertLessEqual(sum(after_create["stock_mass"].values()),
                             sum(before["stock_mass"].values()))
        ledger.reconcile()
        ledger.deliver("T1")
        self.assertEqual(transfer.status, "delivered")
        self.assertEqual(ledger.balance(1)["mass"], {"standard": D("110")})
        self.assertEqual(ledger.balance(1)["energy_kwh"], D("22000"))
        self.assertEqual(ledger.totals()["in_transit_mass"], {})
        self.assertEqual(ledger.totals()["waste_mass"], {})
        self.assertEqual(ledger.totals()["waste_energy_kwh"], D("0"))
        ledger.reconcile()
        with self.assertRaises(ValueError):
            ledger.deliver("T1")

    def test_total_transfer_loss(self):
        ledger = self.ledger
        ledger.create_transfer("T-loss", 2, 1, mass={"standard": 5},
                               energy=500, loss_fraction=1)
        ledger.deliver("T-loss")
        self.assertEqual(ledger.balance(1)["mass"], {"standard": D("100")})
        self.assertEqual(ledger.balance(1)["energy_kwh"], D("20000"))
        self.assertEqual(ledger.balance(2)["mass"], {"standard": D("95")})
        self.assertEqual(ledger.balance(2)["energy_kwh"], D("19500"))
        self.assertEqual(ledger.totals()["waste_mass"], {"standard": D("5")})
        self.assertEqual(ledger.totals()["waste_energy_kwh"], D("500"))
        self.assertEqual(ledger.totals()["in_transit_mass"], {})
        self.assertEqual(ledger.balance(1)["inbound_mass_kg"], D("5"))
        self.assertEqual(ledger.balance(2)["outbound_mass_kg"], D("5"))
        ledger.reconcile()

    def test_full_cap_and_refusal_beyond_cap(self):
        ledger = self.ledger
        ledger.create_transfer("T-cap", 2, 1, mass={"standard": 30},
                               energy=6000)
        ledger.deliver("T-cap")
        self.assertEqual(ledger.balance(2)["outbound_mass_kg"], D("30"))
        self.assertEqual(ledger.balance(2)["outbound_energy_kwh"], D("6000"))
        self.assertEqual(ledger.balance(1)["inbound_mass_kg"], D("30"))
        self.assertEqual(ledger.balance(1)["inbound_energy_kwh"], D("6000"))
        for transfer_id, kwargs in [
            ("over-mass", {"mass": {"standard": 1}}),
            ("over-energy", {"energy": 1}),
        ]:
            before = ledger.balance(1)
            with self.assertRaisesRegex(ValueError, "cap"):
                ledger.create_transfer(transfer_id, 2, 1, **kwargs)
            self.assertEqual(ledger.balance(1), before)
            self.assertNotIn(transfer_id, ledger.transfers)
        ledger.reconcile()

    def test_donor_below_cap_and_full_cap_boundary(self):
        ledger = core.ResourceLedger()
        ledger.register_slot(1)
        ledger.register_slot(2, mass={"standard": 5}, energy=1000)
        ledger.release_stock(2)
        with self.assertRaises(ValueError):
            ledger.create_transfer("too-big", 2, 1, mass={"standard": 10})
        ledger.create_transfer("fits", 2, 1, mass={"standard": 5},
                               energy=1000)
        self.assertEqual(ledger.balance(2)["mass"], {})
        self.assertEqual(ledger.balance(2)["energy_kwh"], D("0"))
        ledger.reconcile()

    def test_duplicate_transfer_ids(self):
        ledger = self.ledger
        ledger.create_transfer("T-dup", 2, 1, mass={"standard": 1})
        for kwargs in ({"mass": {"standard": 1}},
                       {"mass": {"standard": 2}, "energy": 10}):
            with self.assertRaisesRegex(ValueError, "duplicate"):
                ledger.create_transfer("T-dup", 2, 1, **kwargs)
        ledger.deliver("T-dup")
        with self.assertRaisesRegex(ValueError, "duplicate"):
            ledger.create_transfer("T-dup", 2, 1, mass={"standard": 1})
        self.assertEqual(ledger.balance(2)["outbound_mass_kg"], D("1"))
        ledger.reconcile()

    def test_future_donor_unavailable_until_released(self):
        ledger = core.ResourceLedger()
        ledger.register_slot(1)
        ledger.register_slot(2)
        with self.assertRaisesRegex(ValueError, "future donor"):
            ledger.create_transfer("T-future", 2, 1, mass={"standard": 1})
        self.assertNotIn("T-future", ledger.transfers)
        ledger.release_stock(2)
        ledger.create_transfer("T-future", 2, 1, mass={"standard": 1})
        ledger.reconcile()

    def test_dispatch_cost_and_affordability(self):
        ledger = self.ledger
        ledger.create_transfer("T-dispatch", 2, 1, mass={"standard": 10},
                               energy=1000,
                               dispatch_mass={"standard": 1},
                               dispatch_energy=100)
        self.assertEqual(ledger.balance(2)["mass"], {"standard": D("89")})
        self.assertEqual(ledger.balance(2)["energy_kwh"], D("18900"))
        self.assertEqual(ledger.balance(2)["outbound_mass_kg"], D("10"))
        self.assertEqual(ledger.balance(2)["outbound_energy_kwh"], D("1000"))
        ledger.deliver("T-dispatch")
        self.assertEqual(ledger.balance(1)["mass"], {"standard": D("110")})
        self.assertEqual(ledger.totals()["dispatched_mass"],
                         {"standard": D("1")})
        self.assertEqual(ledger.totals()["dispatched_energy_kwh"], D("100"))
        ledger.reconcile()
        thin = core.ResourceLedger()
        thin.register_slot(1)
        thin.register_slot(2, mass={"standard": 10}, energy=1000)
        thin.release_stock(2)
        with self.assertRaises(ValueError):
            thin.create_transfer("unaffordable", 2, 1,
                                 mass={"standard": 10}, energy=1000,
                                 dispatch_mass={"standard": 1})
        self.assertEqual(thin.balance(2)["mass"], {"standard": D("10")})
        thin.reconcile()

    def test_transfer_cannot_raise_cumulative_limits(self):
        ledger = self.ledger
        ledger.consume(1, mass={"standard": 99}, energy=19000)
        ledger.create_transfer("T-limit", 2, 1, mass={"standard": 10},
                               energy=1000)
        ledger.deliver("T-limit")
        self.assertEqual(ledger.balance(1)["mass"], {"standard": D("11")})
        self.assertEqual(ledger.balance(1)["energy_kwh"], D("2000"))
        with self.assertRaisesRegex(ValueError, "cumulative mass"):
            ledger.consume(1, mass={"standard": 2})
        ledger.consume(1, mass={"standard": 1})
        with self.assertRaisesRegex(ValueError, "cumulative mass"):
            ledger.consume(1, mass={"standard": 1})
        ledger.consume(1, energy=1000)
        with self.assertRaisesRegex(ValueError, "cumulative energy"):
            ledger.consume(1, energy=1)
        ledger.reconcile()

    def test_transfer_validation_edges(self):
        ledger = self.ledger
        for kwargs in [
            {"loss_fraction": -0.1},
            {"loss_fraction": 1.1},
            {"energy": -1},
            {"dispatch_energy": -1},
        ]:
            with self.assertRaises(ValueError):
                ledger.create_transfer("bad", 2, 1, **({"mass": {"standard": 1}} | kwargs))
        with self.assertRaises(ValueError):
            ledger.create_transfer("bad-loss", 2, 1, mass={"standard": 1},
                                   loss_fraction=2)
        ledger.reconcile()


class PowerFixtureTests(unittest.TestCase):
    def test_shared_power_ledger_boundaries(self):
        power = core.PowerLedger()
        power.add_load("base", "workshop", 0, 10, 20)
        self.assertEqual(power.active_kw("workshop", 5), D("20"))
        self.assertEqual(power.active_kw("workshop", 10), D("0"))
        self.assertEqual(power.peak_kw("workshop"), D("20"))
        power.add_load("next", "workshop", 10, 20, 20)  # touching boundary
        self.assertEqual(power.peak_kw("workshop"), D("20"))
        with self.assertRaisesRegex(ValueError, "exceeds"):
            power.add_load("overlap", "workshop", 5, 15, 6)
        with self.assertRaises(ValueError):
            power.add_load("single", "workshop", 30, 31, 26)
        with self.assertRaises(ValueError):
            power.add_load("base", "workshop", 30, 31, 1)
        with self.assertRaises(ValueError):
            power.add_load("bad", "workshop", 5, 5, 1)
        with self.assertRaises(ValueError):
            power.add_load("bad-kw", "workshop", 5, 6, 0)
        # Atomic batch: the second load conflicts, so neither is retained.
        with self.assertRaises(ValueError):
            power.add_loads([
                {"load_id": "batch-a", "workshop": "other", "start_hour": 0,
                 "end_hour": 10, "kw": 15},
                {"load_id": "batch-b", "workshop": "other", "start_hour": 5,
                 "end_hour": 15, "kw": 15},
            ])
        with self.assertRaises(KeyError):
            power.load("batch-a")
        self.assertEqual(power.active_kw("other", 6), D("0"))

    def test_occupied_power_blocks_repair_atomically(self):
        ledger = core.ResourceLedger()
        ledger.register_slot(1)
        ledger.power.add_load("occupied", "shared", 0, 20, 25)
        with self.assertRaisesRegex(ValueError, "power"):
            ledger.schedule_repair(1, 0)
        self.assertEqual(ledger.balance(1)["energy_kwh"], D("20000"))
        self.assertEqual(ledger.balance(1)["repair_cycles"], 0)
        self.assertEqual(ledger.balance(1)["time_used_hours"], D("0"))
        self.assertEqual(ledger.power.peak_kw("shared", 0, 17), D("25"))
        ledger.reconcile()
        # The occupying load ends at hour 20 (half-open), so repair may start then.
        repair = ledger.schedule_repair(1, 20)
        self.assertEqual(repair["start_hour"], D("20"))
        self.assertEqual(repair["end_hour"], D("36.4"))
        self.assertEqual(ledger.balance(1)["energy_kwh"], D("19785"))
        self.assertEqual(ledger.balance(1)["repair_cycles"], 1)
        ledger.reconcile()

    def test_partial_occupied_power_also_blocks(self):
        ledger = core.ResourceLedger()
        ledger.register_slot(1)
        ledger.power.add_load("occupied", "shared", 0, 16.4, 20)
        with self.assertRaisesRegex(ValueError, "power"):
            ledger.schedule_repair(1, 0)
        self.assertEqual(ledger.power.peak_kw("shared"), D("20"))
        self.assertEqual(ledger.balance(1)["repair_cycles"], 0)
        ledger.reconcile()


class RepairCycleAndCutoffTests(unittest.TestCase):
    def test_c_five_cycles_and_refusal_of_sixth(self):
        ledger = core.ResourceLedger()
        ledger.register_slot(1)
        build = ledger.record_build(1, "C", start_hour=0)
        self.assertEqual(build["end_hour"], D("1080"))
        self.assertEqual(ledger.balance(1)["mass"], {"standard": D("2.5")})
        self.assertEqual(ledger.balance(1)["energy_kwh"], D("1161.54"))
        self.assertEqual(ledger.balance(1)["time_used_hours"], D("1080"))
        ledger.reconcile()
        for index in range(5):
            start = D("1080") + index * core.REPAIR_HOURS
            ledger.schedule_repair(1, start)
        balance = ledger.balance(1)
        self.assertEqual(balance["repair_cycles"], 5)
        self.assertEqual(balance["energy_kwh"], D("86.54"))
        self.assertEqual(balance["time_used_hours"], D("1162"))
        self.assertEqual(core.hardware_budget("C")["cycles"], 5)
        ledger.reconcile()
        with self.assertRaisesRegex(ValueError, "energy"):
            ledger.schedule_repair(1, 1162)
        self.assertEqual(ledger.balance(1)["repair_cycles"], 5)
        self.assertEqual(ledger.balance(1)["energy_kwh"], D("86.54"))
        ledger.reconcile()

    def test_latest_repair_start_boundary_1183_6(self):
        exact = core.ResourceLedger()
        exact.register_slot(1)
        repair = exact.schedule_repair(1, "1183.6")
        self.assertEqual(repair["end_hour"], D("1200"))
        self.assertEqual(repair["end_hour"], core.WINDOW_HOURS)
        self.assertEqual(exact.balance(1)["repair_cycles"], 1)
        exact.reconcile()
        late = core.ResourceLedger()
        late.register_slot(1)
        with self.assertRaisesRegex(ValueError, "deadline"):
            late.schedule_repair(1, "1183.61")
        self.assertEqual(late.balance(1)["repair_cycles"], 0)
        self.assertEqual(late.balance(1)["energy_kwh"], D("20000"))
        late.reconcile()
        at_deadline = core.ResourceLedger()
        at_deadline.register_slot(1)
        with self.assertRaisesRegex(ValueError, "deadline"):
            at_deadline.schedule_repair(1, "1200")
        at_deadline.reconcile()

    def test_latest_full_restart_boundary(self):
        ledger = core.ResourceLedger()
        ledger.register_slot(1)
        build = ledger.record_build(1, "C", start_hour="120")
        self.assertEqual(build["end_hour"], D("1200"))
        late = core.ResourceLedger()
        late.register_slot(1)
        with self.assertRaisesRegex(ValueError, "deadline"):
            late.record_build(1, "C", start_hour="120.01")
        late.reconcile()

    def test_energy_allowance_alone_cannot_authorize_release(self):
        ledger = core.ResourceLedger()
        ledger.register_slot(1)
        ledger.schedule_repair(1, 0)  # spends the synthetic 215 kWh cycle
        denied = ledger.release_decision(1)
        self.assertFalse(denied["allowed"])
        self.assertEqual(len(denied["reasons"]), 3)
        self.assertFalse(ledger.release_decision(1, verified=True)["allowed"])
        self.assertFalse(ledger.release_decision(
            1, verified=True, reference_ok=True)["allowed"])
        allowed = ledger.release_decision(
            1, verified=True, reference_ok=True, checks_complete=True)
        self.assertTrue(allowed["allowed"])
        self.assertEqual(allowed["reasons"], [])
        ledger.reconcile()


if __name__ == "__main__":
    unittest.main()
