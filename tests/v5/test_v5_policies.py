"""Synthetic tests for the V5 policy matrix and G2 recovery decisions.

Every balance, transfer, loss, power load, timing value and part quantity in
these fixtures is a clearly labelled synthetic accounting input.  They verify
policy ordering, refusal boundaries and logging separation, not physical
reliability or field performance.
"""

import unittest
from decimal import Decimal as D

from simulator.v5 import core, policies


def make_context(**overrides):
    """Synthetic feasible default context for a partial repair."""
    values = {
        "local_mass_kg": {"standard": D("10")},
        "local_energy_kwh": D("5000"),
        "reference_ok": True,
        "verification_ok": True,
    }
    values.update(overrides)
    return policies.RecoveryContext(**values)


def closed_sibling(slot=4, **overrides):
    values = {
        "slot": slot,
        "closed": True,
        "stock_released": True,
        "mass_kg": {"standard": D("1")},
        "energy_kwh": D("1000"),
    }
    values.update(overrides)
    return policies.SiblingState(**values)


class PolicyMatrixTests(unittest.TestCase):
    def test_all_21_cells_are_present_and_unique(self):
        cells = policies.policy_hardware_matrix()
        self.assertEqual(len(cells), 21)
        combinations = [(cell["policy"], cell["hardware"]) for cell in cells]
        expected = [(p, h) for p in policies.POLICY_IDS
                    for h in policies.HARDWARE_DESIGNS]
        self.assertEqual(combinations, expected)
        self.assertEqual(len(set(combinations)), 21)
        for cell in cells:
            self.assertTrue(cell["synthetic"])
            self.assertIn(cell["hardware"], "ABC")
            self.assertIn(cell["policy"], policies.POLICY_IDS)
            budget = core.hardware_budget(cell["hardware"])
            self.assertEqual(cell["build_mass_kg"], budget["build_mass_kg"])
            self.assertEqual(cell["build_energy_kwh"],
                             budget["build_energy_kwh"])
            self.assertEqual(cell["isolated_repair_cycles"], budget["cycles"])

    def test_policy_schedule_and_response_matrix(self):
        specs = {
            "P0": (4, "close", ()),
            "P1": (6, "close", ()),
            "P2": (7, "close", ()),
            "P3": (4, "local_partial",
                   (("local_partial", 8), ("local_partial", 4),
                    ("local_partial", 2))),
            "P4": (4, "replacement", (("replacement", 16),)),
            "P5": (4, "local_then_sibling_partial",
                   (("local_partial", 8), ("local_partial", 4),
                    ("local_partial", 2),
                    ("sibling_transfer_partial", 8),
                    ("sibling_transfer_partial", 4),
                    ("sibling_transfer_partial", 2))),
            "P6": (7, "local_then_sibling_partial_then_replacement",
                   (("local_partial", 8), ("local_partial", 4),
                    ("local_partial", 2),
                    ("sibling_transfer_partial", 8),
                    ("sibling_transfer_partial", 4),
                    ("sibling_transfer_partial", 2),
                    ("replacement", 16))),
        }
        cells = policies.policy_hardware_matrix()
        for policy, (protected, response, sequence) in specs.items():
            self.assertEqual(policies.POLICY_CONFIGS[policy]["protected_slots"],
                             protected)
            self.assertEqual(policies.POLICY_CONFIGS[policy]["response"],
                             response)
            self.assertEqual(policies.candidate_sequence(policy), sequence)
            for cell in (item for item in cells if item["policy"] == policy):
                self.assertEqual(cell["protected_slots"], protected)
                self.assertEqual(cell["response"], response)
                self.assertEqual(cell["candidate_actions"], sequence)

    def test_every_cell_instantiates_an_engine(self):
        for cell in policies.policy_hardware_matrix():
            engine = policies.PolicyEngine(cell["policy"], cell["hardware"])
            self.assertEqual(engine.policy, cell["policy"])
            self.assertEqual(engine.hardware, cell["hardware"])
            self.assertFalse(engine.opportunity_consumed)

    def test_hardware_cycles_and_validation(self):
        self.assertEqual([core.hardware_budget(h)["cycles"] for h in "ABC"],
                         [7, 3, 5])
        for keyword, value in (("P9", "P9"), ("", "")):
            with self.assertRaises(ValueError):
                policies.candidate_sequence(keyword)
            with self.assertRaises(ValueError):
                policies.PolicyEngine(value, "C")
        for bad in ("D", "a", None):
            with self.assertRaises(ValueError):
                policies.PolicyEngine("P6", bad)
        self.assertEqual(
            {slot: policies.sibling_slot(slot) for slot in (3, 4, 5, 6)},
            {3: 4, 4: 3, 5: 6, 6: 5},
        )
        for bad in (1, 2, 7, 127, True, "3"):
            with self.assertRaises(ValueError):
                policies.sibling_slot(bad)


class P6OrderingAndSelectionTests(unittest.TestCase):
    def test_p6_evaluates_local_then_sibling_then_replacement_in_order(self):
        engine = policies.PolicyEngine("P6", "C")
        context = make_context(local_mass_kg={"standard": D("0")},
                               local_energy_kwh=D("0"),
                               sibling=closed_sibling(4, mass_kg={},
                                                      energy_kwh=D("0")))
        # The donor is closed but empty, so all candidates are refused and the
        # replacement has no local stock either.
        decision = engine.evaluate_failure(3, 10, context)
        self.assertTrue(decision.consumed_opportunity)
        self.assertIsNone(decision.selected)
        self.assertEqual(
            [(item.kind, item.cap) for item in decision.evaluations],
            [("local_partial", 8), ("local_partial", 4),
             ("local_partial", 2), ("sibling_transfer_partial", 8),
             ("sibling_transfer_partial", 4),
             ("sibling_transfer_partial", 2), ("replacement", 16)],
        )
        self.assertTrue(all(not item.feasible for item in decision.evaluations))
        self.assertEqual(len(decision.refused), 7)
        self.assertEqual(len(engine.selected_actions), 0)
        self.assertEqual(len(engine.log.refusals), 7)
        self.assertEqual(engine.log.defective_releases, [])

    def test_p6_selects_first_feasible_local_cap_and_stops(self):
        engine = policies.PolicyEngine("P6", "C")
        decision = engine.evaluate_failure(3, 10, make_context())
        self.assertTrue(decision.consumed_opportunity)
        self.assertIsNotNone(decision.selected)
        action = decision.selected
        self.assertEqual(action.kind, "local_partial")
        self.assertEqual(action.cap, 8)
        self.assertEqual(action.restored_capacity, 8)
        self.assertEqual(action.start_hour, D("10"))
        self.assertEqual(action.end_hour, D("26.4"))
        self.assertEqual(action.required_mass,
                         {"standard": policies.SYNTHETIC_REPAIR_KIT_MASS_KG})
        self.assertEqual(action.required_energy_kwh, core.REPAIR_KWH)
        self.assertEqual(action.donor_slot, None)
        self.assertEqual([(item.kind, item.cap) for item in decision.evaluations],
                         [("local_partial", 8)])
        self.assertEqual(len(engine.selected_actions), 1)
        self.assertTrue(engine.attempted)
        self.assertEqual(len(engine.log.refusals), 0)

    def test_p6_local_fails_stock_then_closed_sibling_transfer_selected(self):
        engine = policies.PolicyEngine("P6", "C")
        context = make_context(local_mass_kg={"standard": D("0")},
                               local_energy_kwh=D("0"),
                               sibling=closed_sibling(3))
        decision = engine.evaluate_failure(4, 10, context)
        self.assertEqual(
            [(item.kind, item.cap) for item in decision.evaluations],
            [("local_partial", 8), ("local_partial", 4),
             ("local_partial", 2), ("sibling_transfer_partial", 8)],
        )
        action = decision.selected
        self.assertIsNotNone(action)
        self.assertEqual(action.kind, "sibling_transfer_partial")
        self.assertEqual(action.cap, 8)
        self.assertEqual(action.donor_slot, 3)
        self.assertEqual(
            action.transfer_mass,
            {"standard": policies.SYNTHETIC_REPAIR_KIT_MASS_KG},
        )
        self.assertEqual(action.transfer_energy_kwh, core.REPAIR_KWH)
        self.assertEqual(len(engine.selected_actions), 1)

    def test_p6_replacement_is_reached_only_after_all_partial_options(self):
        engine = policies.PolicyEngine("P6", "C")
        # Synthetic 5 kW load on the shared workshop blocks the 25 kW repair
        # cycle but leaves room for the ~17.4 kW synthetic replacement build.
        context = make_context(
            local_mass_kg={"standard": D("100")},
            local_energy_kwh=D("20000"),
            existing_loads=(policies.PowerLoadSpec(
                "other-build", "shared", D("0"), D("1200"), D("5")),))
        decision = engine.evaluate_failure(3, 10, context)
        self.assertEqual(
            [(item.kind, item.cap) for item in decision.evaluations],
            [("local_partial", 8), ("local_partial", 4),
             ("local_partial", 2), ("sibling_transfer_partial", 8),
             ("sibling_transfer_partial", 4),
             ("sibling_transfer_partial", 2), ("replacement", 16)],
        )
        action = decision.selected
        self.assertIsNotNone(action)
        self.assertEqual(action.kind, "replacement")
        self.assertEqual(action.cap, 16)
        self.assertEqual(action.restored_capacity, 16)
        self.assertEqual(action.required_mass,
                         {"standard": core.hardware_budget("C")["build_mass_kg"]})
        self.assertEqual(action.required_energy_kwh,
                         core.hardware_budget("C")["build_energy_kwh"])
        self.assertEqual(action.end_hour, D("1090"))
        self.assertEqual(len(engine.log.refusals), 6)
        self.assertEqual(len(engine.selected_actions), 1)

    def test_p3_p4_p5_candidate_surfaces(self):
        p3 = policies.PolicyEngine("P3", "C")
        d3 = p3.evaluate_failure(3, 10, make_context(
            local_mass_kg={"standard": D("0")}, local_energy_kwh=D("0")))
        self.assertEqual([(e.kind, e.cap) for e in d3.evaluations],
                         [("local_partial", 8), ("local_partial", 4),
                          ("local_partial", 2)])
        self.assertIsNone(d3.selected)

        p4 = policies.PolicyEngine("P4", "C")
        budget = core.hardware_budget("C")
        d4 = p4.evaluate_failure(3, 10, make_context(
            local_mass_kg={"standard": budget["build_mass_kg"]},
            local_energy_kwh=budget["build_energy_kwh"]))
        self.assertEqual([(e.kind, e.cap) for e in d4.evaluations],
                         [("replacement", 16)])
        self.assertEqual(d4.selected.kind, "replacement")

        p5 = policies.PolicyEngine("P5", "C")
        d5 = p5.evaluate_failure(4, 10, make_context(
            local_mass_kg={"standard": D("0")}, local_energy_kwh=D("0"),
            sibling=closed_sibling(3)))
        self.assertEqual(
            [(e.kind, e.cap) for e in d5.evaluations],
            [("local_partial", 8), ("local_partial", 4),
             ("local_partial", 2), ("sibling_transfer_partial", 8)],
        )
        self.assertEqual(d5.selected.kind, "sibling_transfer_partial")
        # P5 never falls through to a replacement.
        blocked = policies.PolicyEngine("P5", "C").evaluate_failure(
            3, 10, make_context(local_mass_kg={"standard": D("0")},
                                local_energy_kwh=D("0"),
                                reference_ok=False))
        self.assertNotIn("replacement", [e.kind for e in blocked.evaluations])

    def test_close_policies_decline_without_candidates(self):
        for policy in ("P0", "P1", "P2"):
            engine = policies.PolicyEngine(policy, "B")
            decision = engine.evaluate_failure(3, 10, make_context())
            self.assertTrue(decision.consumed_opportunity)
            self.assertIsNone(decision.selected)
            self.assertEqual(decision.evaluations, ())
            self.assertIn("closes", decision.decline_reason)
            self.assertTrue(engine.opportunity_consumed)
            self.assertEqual(engine.log.refusals, [])


class GlobalOpportunityTests(unittest.TestCase):
    def test_one_opportunity_consumed_at_first_decline(self):
        engine = policies.PolicyEngine("P6", "C")
        first = engine.evaluate_failure(3, 10, make_context(reference_ok=False))
        self.assertTrue(first.consumed_opportunity)
        self.assertIsNone(first.selected)
        self.assertTrue(engine.opportunity_consumed)
        refusals_after_first = len(engine.log.refusals)
        self.assertEqual(refusals_after_first, 7)
        second = engine.evaluate_failure(4, 20, make_context())
        self.assertFalse(second.consumed_opportunity)
        self.assertIsNone(second.selected)
        self.assertEqual(second.evaluations, ())
        self.assertIn("already consumed", second.decline_reason)
        self.assertEqual(len(engine.selected_actions), 0)
        self.assertEqual(len(engine.log.refusals), refusals_after_first)

    def test_close_policy_and_known_g1_loss_consume_opportunity(self):
        close = policies.PolicyEngine("P2", "A")
        d1 = close.evaluate_failure(5, 10, make_context())
        self.assertTrue(d1.consumed_opportunity)
        self.assertTrue(close.opportunity_consumed)
        d2 = close.evaluate_failure(6, 20, make_context())
        self.assertFalse(d2.consumed_opportunity)
        self.assertIn("already consumed", d2.decline_reason)

        g1_loss = policies.PolicyEngine("P6", "A")
        lost = g1_loss.evaluate_failure(
            3, 10, make_context(known_g1_loss=True))
        self.assertTrue(lost.consumed_opportunity)
        self.assertIsNone(lost.selected)
        self.assertEqual(lost.evaluations, ())
        self.assertIn("known G1 loss", lost.decline_reason)

    def test_simultaneous_pair_resolved_in_ascending_slot_order(self):
        engine = policies.PolicyEngine("P6", "C")
        decisions = engine.evaluate_detected_failures([
            {"slot": 6, "detected_hour": 24, "context": make_context()},
            {"slot": 3, "detected_hour": 24, "context": make_context()},
        ])
        self.assertEqual([d.failed_slot for d in decisions], [3, 6])
        self.assertIsNotNone(decisions[0].selected)
        self.assertTrue(decisions[0].consumed_opportunity)
        self.assertIsNone(decisions[1].selected)
        self.assertFalse(decisions[1].consumed_opportunity)
        self.assertIn("already consumed", decisions[1].decline_reason)
        self.assertEqual(len(engine.selected_actions), 1)

    def test_simultaneous_pair_first_decline_also_consumes(self):
        engine = policies.PolicyEngine("P6", "C")
        bad = make_context(reference_ok=False)
        decisions = engine.evaluate_detected_failures([
            (5, 6, make_context()),
            (3, 6, bad),
        ])
        self.assertEqual([d.failed_slot for d in decisions], [3, 5])
        self.assertTrue(decisions[0].consumed_opportunity)
        self.assertIsNone(decisions[0].selected)
        self.assertFalse(decisions[1].consumed_opportunity)
        self.assertEqual(decisions[1].evaluations, ())
        self.assertEqual(len(engine.selected_actions), 0)

    def test_no_post_attempt_escalation(self):
        engine = policies.PolicyEngine("P6", "C")
        first = engine.evaluate_failure(3, 10, make_context())
        self.assertIsNotNone(first.selected)
        with self.assertRaises(TypeError):
            engine.record_attempt_outcome("failed")
        engine.record_attempt_outcome(False)
        self.assertIs(engine.attempt_result, False)
        escalated = engine.evaluate_failure(4, 20, make_context())
        self.assertFalse(escalated.consumed_opportunity)
        self.assertIsNone(escalated.selected)
        self.assertEqual(escalated.evaluations, ())
        self.assertIn("no post-attempt escalation", escalated.decline_reason)
        self.assertEqual(len(engine.selected_actions), 1)
        self.assertEqual([a.kind for a in engine.selected_actions],
                         ["local_partial"])
        with self.assertRaises(ValueError):
            policies.PolicyEngine("P6", "C").record_attempt_outcome(True)


class StockAndTimeTests(unittest.TestCase):
    def test_local_stock_mass_and_energy_checks(self):
        engine = policies.PolicyEngine("P3", "C")
        thin_mass = engine.evaluate_failure(
            3, 10, make_context(
                local_mass_kg={"standard": D("0.005")}))
        self.assertIsNone(thin_mass.selected)
        self.assertEqual(
            [e.cap for e in thin_mass.evaluations], [8, 4, 2])
        self.assertTrue(any("insufficient local stock" in reason
                            for reason in thin_mass.evaluations[0].reasons))

        engine = policies.PolicyEngine("P3", "C")
        thin_energy = engine.evaluate_failure(
            3, 10, make_context(local_energy_kwh=D("214.99")))
        self.assertIsNone(thin_energy.selected)
        self.assertTrue(any("insufficient local stock energy" in reason
                            for reason in thin_energy.evaluations[0].reasons))

    def test_cumulative_slot_limits_cannot_be_enlarged(self):
        mass_engine = policies.PolicyEngine("P3", "C")
        mass_decision = mass_engine.evaluate_failure(
            3, 10, make_context(
                consumed_mass_kg={"standard": D("99.995")}))
        self.assertIsNone(mass_decision.selected)
        self.assertTrue(any("cumulative mass" in reason
                            for reason in mass_decision.evaluations[0].reasons))

        energy_engine = policies.PolicyEngine("P3", "C")
        energy_decision = energy_engine.evaluate_failure(
            3, 10, make_context(consumed_energy_kwh=D("19785.01")))
        self.assertIsNone(energy_decision.selected)
        self.assertTrue(any("cumulative energy" in reason
                            for reason in energy_decision.evaluations[0].reasons))

        exact_engine = policies.PolicyEngine("P3", "C")
        exact = exact_engine.evaluate_failure(
            3, 10, make_context(consumed_energy_kwh=D("19785")))
        self.assertIsNotNone(exact.selected)

    def test_replacement_stock_requirements_for_all_hardware(self):
        for hardware in "ABC":
            budget = core.hardware_budget(hardware)
            engine = policies.PolicyEngine("P4", hardware)
            exact = engine.evaluate_failure(
                3, 10, make_context(
                    local_mass_kg={"standard": budget["build_mass_kg"]},
                    local_energy_kwh=budget["build_energy_kwh"]))
            self.assertIsNotNone(exact.selected, hardware)
            self.assertEqual(exact.selected.cap, 16)
            self.assertEqual(
                exact.selected.required_mass,
                {"standard": budget["build_mass_kg"]})
            self.assertEqual(
                exact.selected.required_energy_kwh,
                budget["build_energy_kwh"])

            low_mass = policies.PolicyEngine("P4", hardware).evaluate_failure(
                3, 10, make_context(
                    local_mass_kg={"standard":
                                   budget["build_mass_kg"] - D("0.01")},
                    local_energy_kwh=budget["build_energy_kwh"]))
            self.assertIsNone(low_mass.selected, hardware)
            low_energy = policies.PolicyEngine("P4", hardware).evaluate_failure(
                3, 10, make_context(
                    local_mass_kg={"standard": budget["build_mass_kg"]},
                    local_energy_kwh=budget["build_energy_kwh"] - D("0.01")))
            self.assertIsNone(low_energy.selected, hardware)

    def test_partial_repair_latest_start_boundary_1183_6(self):
        exact = policies.PolicyEngine("P3", "C").evaluate_failure(
            3, "1183.6", make_context())
        self.assertIsNotNone(exact.selected)
        self.assertEqual(exact.selected.end_hour, D("1200"))
        self.assertEqual(exact.selected.end_hour, core.WINDOW_HOURS)

        late = policies.PolicyEngine("P3", "C").evaluate_failure(
            3, "1183.61", make_context())
        self.assertIsNone(late.selected)
        self.assertEqual(len(late.evaluations), 3)
        self.assertTrue(all(any("remaining time" in reason
                                for reason in item.reasons)
                            for item in late.evaluations))

        at_deadline = policies.PolicyEngine("P3", "C").evaluate_failure(
            3, "1200", make_context())
        self.assertIsNone(at_deadline.selected)

    def test_full_replacement_latest_start_boundary_120(self):
        context = make_context(
            local_mass_kg={"standard": D("100")},
            local_energy_kwh=D("20000"))
        exact = policies.PolicyEngine("P4", "C").evaluate_failure(
            3, "120", context)
        self.assertIsNotNone(exact.selected)
        self.assertEqual(exact.selected.end_hour, D("1200"))

        late = policies.PolicyEngine("P4", "C").evaluate_failure(
            3, "120.01", context)
        self.assertIsNone(late.selected)
        self.assertTrue(any("remaining time" in reason
                            for reason in late.evaluations[0].reasons))

        after_120_with_kit = policies.PolicyEngine("P6", "C").evaluate_failure(
            3, "120.01", make_context(
                local_mass_kg={"standard": D("100")},
                local_energy_kwh=D("20000"),
                existing_loads=(policies.PowerLoadSpec(
                    "occupied", "shared", D("0"), D("1200"), D("5")),)))
        self.assertIsNone(after_120_with_kit.selected)
        self.assertTrue(all(not item.feasible
                            for item in after_120_with_kit.evaluations))
        self.assertTrue(any("replacement" in reason or "remaining time" in reason
                            for reason in after_120_with_kit.evaluations[-1].reasons))

    def test_transfer_transit_is_charged_once_before_repair(self):
        context = make_context(
            local_mass_kg={"standard": D("0")},
            local_energy_kwh=D("0"),
            sibling=closed_sibling(3, mass_kg={"standard": D("10")},
                                   energy_kwh=D("5000")),
            transfer_transit_hours=D("5"),
        )
        decision = policies.PolicyEngine("P5", "C").evaluate_failure(
            4, "1180", context)
        self.assertIsNone(decision.selected)
        self.assertEqual(len(decision.evaluations), 6)
        sibling_rows = [item for item in decision.evaluations
                        if item.kind == "sibling_transfer_partial"]
        self.assertEqual(len(sibling_rows), 3)
        self.assertTrue(all(any("remaining time" in reason
                                for reason in item.reasons)
                            for item in sibling_rows))


class SiblingDonorTests(unittest.TestCase):
    def _sibling_context(self, sibling, **overrides):
        values = {
            "local_mass_kg": {"standard": D("0")},
            "local_energy_kwh": D("0"),
            "sibling": sibling,
        }
        values.update(overrides)
        return make_context(**values)

    def test_only_closed_released_sibling_can_donate(self):
        cases = [
            (closed_sibling(4, closed=False),
             "not closed"),
            (closed_sibling(4, stock_released=False),
             "stock not released"),
            (closed_sibling(5), "not the closed sibling"),
        ]
        for sibling, expected in cases:
            engine = policies.PolicyEngine("P5", "C")
            decision = engine.evaluate_failure(
                3, 10, self._sibling_context(sibling))
            self.assertIsNone(decision.selected)
            sibling_rows = [item for item in decision.evaluations
                            if item.kind == "sibling_transfer_partial"]
            self.assertEqual(len(sibling_rows), 3)
            self.assertTrue(all(any(expected in reason
                                    for reason in item.reasons)
                                for item in sibling_rows), expected)

    def test_future_second_child_cannot_donate_but_closed_first_can(self):
        # Failed first child slot 3 sees its sibling slot 4 still open.
        first = policies.PolicyEngine("P5", "C").evaluate_failure(
            3, 10, self._sibling_context(closed_sibling(4, closed=False)))
        self.assertIsNone(first.selected)
        # Failed second child slot 4 may draw from closed first child slot 3.
        second = policies.PolicyEngine("P5", "C").evaluate_failure(
            4, 10, self._sibling_context(closed_sibling(3)))
        self.assertIsNotNone(second.selected)
        self.assertEqual(second.selected.donor_slot, 3)
        self.assertEqual(second.selected.kind, "sibling_transfer_partial")

    def test_closed_flag_cannot_make_a_future_donor_available(self):
        for first in (3, 5):
            ctx = self._sibling_context(closed_sibling(first + 1))
            for policy in ("P5", "P6"):
                d = policies.PolicyEngine(policy, "C").evaluate_failure(first, 10, ctx)
                self.assertIsNone(d.selected)
                self.assertTrue(any("future second child cannot donate" in row.reasons
                                    for row in d.evaluations))

    def test_dispatch_without_matching_payload(self):
        for policy in ("P5", "P6"):
            for mass, energy, donor in [
                ({}, 215, closed_sibling(3, energy_kwh=0, dispatch_energy_kwh=5)),
                ({"standard": 1}, 0, closed_sibling(3, dispatch_mass_kg={"fuel": 1})),
                ({}, 215, closed_sibling(3, dispatch_mass_kg={"fuel": 1})),
            ]:
                ctx = self._sibling_context(donor, local_mass_kg=mass, local_energy_kwh=energy)
                d = policies.PolicyEngine(policy, "C").evaluate_failure(4, 10, ctx)
                self.assertIsNone(d.selected)
                self.assertTrue(any("insufficient free donor" in reason
                                    for row in d.evaluations for reason in row.reasons))
            donor = closed_sibling(3, energy_kwh=5, dispatch_energy_kwh=5)
            ctx = self._sibling_context(donor, local_energy_kwh=215)
            d = policies.PolicyEngine(policy, "C").evaluate_failure(4, 10, ctx)
            self.assertEqual(d.selected.dispatch_energy_kwh, 5)

    def test_donor_commitments_reserve_outstanding_obligations(self):
        # 0.02 kg total, 0.015 kg committed leaves 0.005 kg free < 0.01 kg gap.
        blocked = policies.PolicyEngine("P5", "C").evaluate_failure(
            4, 10, self._sibling_context(closed_sibling(
                3, mass_kg={"standard": D("0.02")},
                committed_mass_kg={"standard": D("0.015")})))
        self.assertIsNone(blocked.selected)
        sibling_rows = [item for item in blocked.evaluations
                        if item.kind == "sibling_transfer_partial"]
        self.assertTrue(all(any("insufficient free donor" in reason
                                for reason in item.reasons)
                            for item in sibling_rows))

        allowed = policies.PolicyEngine("P5", "C").evaluate_failure(
            4, 10, self._sibling_context(closed_sibling(
                3, mass_kg={"standard": D("0.03")},
                committed_mass_kg={"standard": D("0.015")})))
        self.assertIsNotNone(allowed.selected)
        self.assertEqual(allowed.selected.kind, "sibling_transfer_partial")

    def test_dispatch_cost_must_be_affordable(self):
        blocked = policies.PolicyEngine("P5", "C").evaluate_failure(
            4, 10, self._sibling_context(closed_sibling(
                3, mass_kg={"standard": D("0.02")},
                dispatch_mass_kg={"standard": D("0.015")})))
        self.assertIsNone(blocked.selected)
        sibling_rows = [item for item in blocked.evaluations
                        if item.kind == "sibling_transfer_partial"]
        self.assertTrue(any("insufficient free donor" in reason
                            for reason in sibling_rows[0].reasons))

        allowed = policies.PolicyEngine("P5", "C").evaluate_failure(
            4, 10, self._sibling_context(closed_sibling(
                3, mass_kg={"standard": D("0.02")},
                dispatch_mass_kg={"standard": D("0.005")})))
        self.assertIsNotNone(allowed.selected)
        self.assertEqual(allowed.selected.dispatch_mass,
                         {"standard": D("0.005")})

        energy_blocked = policies.PolicyEngine("P5", "C").evaluate_failure(
            4, 10, self._sibling_context(closed_sibling(
                3, mass_kg={"standard": D("0.02")},
                energy_kwh=D("230"),
                dispatch_energy_kwh=D("20"))))
        self.assertIsNone(energy_blocked.selected)
        energy_rows = [item for item in energy_blocked.evaluations
                       if item.kind == "sibling_transfer_partial"]
        self.assertTrue(any("insufficient free donor stock energy" in reason
                            for reason in energy_rows[0].reasons))

    def test_transfer_lifetime_caps_and_compatibility(self):
        # Outbound / inbound mass and energy caps each block the transfer.
        blocked_cases = [
            (closed_sibling(3, outbound_mass_kg=D("29.995")),
             "outbound mass cap"),
            (closed_sibling(3, outbound_energy_kwh=D("5985")),
             "outbound energy cap"),
        ]
        for sibling, expected in blocked_cases:
            decision = policies.PolicyEngine("P5", "C").evaluate_failure(
                4, 10, self._sibling_context(sibling))
            self.assertIsNone(decision.selected)
            rows = [item for item in decision.evaluations
                    if item.kind == "sibling_transfer_partial"]
            self.assertTrue(any(expected in reason
                                for reason in rows[0].reasons), expected)

        inbound_mass = policies.PolicyEngine("P5", "C").evaluate_failure(
            4, 10, self._sibling_context(
                closed_sibling(3),
                recipient_inbound_mass_kg=D("29.995")))
        self.assertIsNone(inbound_mass.selected)
        inbound_energy = policies.PolicyEngine("P5", "C").evaluate_failure(
            4, 10, self._sibling_context(
                closed_sibling(3),
                recipient_inbound_energy_kwh=D("5985")))
        self.assertIsNone(inbound_energy.selected)
        for decision, expected in ((inbound_mass, "inbound mass cap"),
                                   (inbound_energy, "inbound energy cap")):
            rows = [item for item in decision.evaluations
                    if item.kind == "sibling_transfer_partial"]
            self.assertTrue(any(expected in reason
                                for reason in rows[0].reasons), expected)

        incompatible = policies.PolicyEngine("P5", "C").evaluate_failure(
            4, 10, self._sibling_context(closed_sibling(
                3, compatible_materials=("exotic",))))
        self.assertIsNone(incompatible.selected)
        rows = [item for item in incompatible.evaluations
                if item.kind == "sibling_transfer_partial"]
        self.assertTrue(any("incompatible donor material" in reason
                            for reason in rows[0].reasons))

        wrong_material = policies.PolicyEngine("P5", "C").evaluate_failure(
            4, 10, self._sibling_context(closed_sibling(
                3, mass_kg={"exotic": D("1")})))
        self.assertIsNone(wrong_material.selected)

    def test_transfer_loss_grosses_up_and_total_loss_is_refused(self):
        lossy = policies.PolicyEngine("P5", "C").evaluate_failure(
            4, 10, self._sibling_context(
                closed_sibling(3, mass_kg={"standard": D("0.02")},
                               energy_kwh=D("430")),
                transfer_loss_fraction=D("0.5")))
        self.assertIsNotNone(lossy.selected)
        self.assertEqual(lossy.selected.transfer_loss_fraction, D("0.5"))
        self.assertEqual(lossy.selected.transfer_mass,
                         {"standard": D("0.02")})
        self.assertEqual(lossy.selected.transfer_energy_kwh, D("430"))

        total_loss = policies.PolicyEngine("P5", "C").evaluate_failure(
            4, 10, self._sibling_context(
                closed_sibling(3, mass_kg={"standard": D("10")},
                               energy_kwh=D("5000")),
                transfer_loss_fraction=D("1")))
        self.assertIsNone(total_loss.selected)
        rows = [item for item in total_loss.evaluations
                if item.kind == "sibling_transfer_partial"]
        self.assertTrue(all(any("total transfer loss" in reason
                                for reason in item.reasons)
                            for item in rows))


class PeakPowerAndChecksTests(unittest.TestCase):
    def test_occupied_workshop_blocks_repair_atomically(self):
        ledger = core.ResourceLedger()
        ledger.register_slot(1)
        ledger.power.add_load("occupied", "shared", 0, 20, 25)
        loads = policies.snapshot_power_loads(ledger.power)
        decision = policies.PolicyEngine("P3", "C").evaluate_failure(
            3, 0, make_context(existing_loads=loads))
        self.assertIsNone(decision.selected)
        self.assertTrue(all(any("peak power" in reason
                                for reason in item.reasons)
                            for item in decision.evaluations))

        # Touching half-open boundary at the repair end does not overlap.
        boundary = core.ResourceLedger()
        boundary.register_slot(1)
        boundary.power.add_load("next", "shared", "16.4", 20, 25)
        allowed = policies.PolicyEngine("P3", "C").evaluate_failure(
            3, 0, make_context(
                existing_loads=policies.snapshot_power_loads(boundary.power)))
        self.assertIsNotNone(allowed.selected)

    def test_replacement_peak_check_and_other_workshop(self):
        occupied = core.PowerLedger()
        occupied.add_load("other", "shared", 0, 1200, 8)
        context = make_context(
            local_mass_kg={"standard": D("100")},
            local_energy_kwh=D("20000"),
            existing_loads=policies.snapshot_power_loads(occupied))
        blocked = policies.PolicyEngine("P4", "C").evaluate_failure(
            3, 10, context)
        self.assertIsNone(blocked.selected)
        self.assertTrue(any("peak power" in reason
                            for reason in blocked.evaluations[0].reasons))

        room = core.PowerLedger()
        room.add_load("other", "shared", 0, 1200, 7)
        allowed = policies.PolicyEngine("P4", "C").evaluate_failure(
            3, 10, make_context(
                local_mass_kg={"standard": D("100")},
                local_energy_kwh=D("20000"),
                existing_loads=policies.snapshot_power_loads(room)))
        self.assertIsNotNone(allowed.selected)

        other_workshop = policies.PowerLoadSpec(
            "elsewhere", "other", D("0"), D("1200"), D("25"))
        unaffected = policies.PolicyEngine("P3", "C").evaluate_failure(
            3, 10, make_context(existing_loads=(other_workshop,)))
        self.assertIsNotNone(unaffected.selected)

    def test_workshop_cap_and_unknown_power_limit(self):
        capped = policies.PolicyEngine("P3", "C").evaluate_failure(
            3, 10, make_context(workshop_caps_kw={"shared": D("10")}))
        self.assertIsNone(capped.selected)
        self.assertTrue(any("peak power" in reason
                            for reason in capped.evaluations[0].reasons))

        unknown = policies.PolicyEngine("P3", "C").evaluate_failure(
            3, 10, make_context(shared_supply_kw=None))
        self.assertIsNone(unknown.selected)
        self.assertTrue(all(any("unknown mandatory limit" in reason
                                for reason in item.reasons)
                            for item in unknown.evaluations))

    def test_reference_verification_and_unknown_limits_block(self):
        flag_cases = [
            ({"reference_ok": False}, "independent reference unavailable"),
            ({"verification_ok": False}, "verification unavailable"),
            ({"reference_ok": None}, "unknown mandatory limit: independent reference"),
            ({"verification_ok": None}, "unknown mandatory limit: verification"),
            ({"unknown_limits": ("repair kit condition",)},
             "unknown mandatory limit: repair kit condition"),
            ({"local_mass_kg": None}, "unknown mandatory limit: local stock mass"),
            ({"local_energy_kwh": None},
             "unknown mandatory limit: local stock energy"),
        ]
        for overrides, expected in flag_cases:
            decision = policies.PolicyEngine("P6", "C").evaluate_failure(
                3, 10, make_context(**overrides))
            self.assertIsNone(decision.selected, expected)
            self.assertEqual(len(decision.evaluations), 7, expected)
            self.assertTrue(all(any(expected in reason
                                    for reason in item.reasons)
                                for item in decision.evaluations), expected)
            self.assertEqual(len(decision.refused), 7)

        unknown_tuple = policies.PolicyEngine("P3", "C").evaluate_failure(
            3, 10, make_context(unknown_limits=("power queue", "donor age")))
        self.assertTrue(any("unknown mandatory limit: power queue" in reason
                            for reason in unknown_tuple.evaluations[0].reasons))
        self.assertTrue(any("unknown mandatory limit: donor age" in reason
                            for reason in unknown_tuple.evaluations[0].reasons))

    def test_unsupported_restricted_cap_blocks_action(self):
        decision = policies.PolicyEngine("P3", "C").evaluate_failure(
            3, 10, make_context(
                local_mass_kg={"standard": D("0")},
                local_energy_kwh=D("0"),
                supported_caps=(8, 4)))
        self.assertEqual([item.cap for item in decision.evaluations], [8, 4, 2])
        self.assertFalse(decision.evaluations[2].feasible)
        self.assertTrue(any("unsupported restricted specification" in reason
                            for reason in decision.evaluations[2].reasons))

        # If the supported set includes the first cap, the action is available.
        supported = policies.PolicyEngine("P3", "C").evaluate_failure(
            3, 10, make_context(supported_caps=(8,)))
        self.assertIsNotNone(supported.selected)
        self.assertEqual(supported.selected.cap, 8)


class RefusalAndDefectiveReleaseLogTests(unittest.TestCase):
    def test_refusals_and_defective_releases_are_separate(self):
        engine = policies.PolicyEngine("P3", "C")
        decision = engine.evaluate_failure(
            3, 10, make_context(reference_ok=False))
        self.assertEqual(len(engine.log.refusals), 3)
        self.assertEqual(engine.log.defective_release_count(), 0)
        self.assertTrue(all(record.category == "infeasible_action"
                            for record in engine.log.refusals))
        self.assertIsNone(decision.selected)

        # False acceptance is a defective release, not a refusal.
        engine.log.record_release_outcome(
            slot=7, time_hour=50, released=True, defective=True,
            policy="P3", hardware="C", reason="synthetic false accept")
        self.assertEqual(engine.log.defective_release_count(), 1)
        self.assertEqual(engine.log.refusal_count(), 3)
        self.assertEqual(engine.log.defective_releases[0].slot, 7)
        self.assertIn("false accept",
                      engine.log.defective_releases[0].reason)

        # Refusing a good candidate is a refusal, never a defective release.
        engine.log.record_release_outcome(
            slot=8, time_hour=60, released=False, defective=False,
            policy="P3", hardware="C",
            reason="good candidate refused on missing reference")
        self.assertEqual(engine.log.defective_release_count(), 1)
        self.assertEqual(engine.log.refusal_count(), 4)
        self.assertEqual(engine.log.refusals[-1].category, "release_refusal")

        # A caught bad candidate that is refused is also a refusal only.
        engine.log.record_release_outcome(
            slot=9, time_hour=70, released=False, defective=True,
            policy="P3", hardware="C", reason="bad candidate quarantined")
        self.assertEqual(engine.log.defective_release_count(), 1)
        self.assertEqual(engine.log.refusal_count(), 5)

        # A good release records neither a refusal nor a defective release.
        engine.log.record_release_outcome(
            slot=10, time_hour=80, released=True, defective=False,
            policy="P3", hardware="C")
        self.assertEqual(engine.log.defective_release_count(), 1)
        self.assertEqual(engine.log.refusal_count(), 5)

    def test_refusal_evidence_records_order_and_reasons(self):
        engine = policies.PolicyEngine("P6", "C")
        engine.evaluate_failure(
            3, 10, make_context(local_mass_kg={"standard": D("0")},
                                local_energy_kwh=D("0"),
                                sibling=closed_sibling(4, closed=False)))
        self.assertEqual(engine.log.refusal_count(), 7)
        self.assertEqual(
            [(r.action_kind, r.cap) for r in engine.log.refusals],
            [("local_partial", 8), ("local_partial", 4),
             ("local_partial", 2), ("sibling_transfer_partial", 8),
             ("sibling_transfer_partial", 4),
             ("sibling_transfer_partial", 2), ("replacement", 16)],
        )
        sibling_records = [r for r in engine.log.refusals
                           if r.action_kind == "sibling_transfer_partial"]
        self.assertTrue(all(any("not closed" in reason
                                for reason in record.reasons)
                            for record in sibling_records))
        self.assertTrue(all(record.synthetic
                            for record in engine.log.refusals))
        self.assertEqual(engine.log.defective_releases, [])


class InputValidationTests(unittest.TestCase):
    def test_engine_and_context_validation(self):
        engine = policies.PolicyEngine("P6", "C")
        for bad_slot in (1, 2, 7, 127, True, "3"):
            with self.assertRaises(ValueError):
                engine.evaluate_failure(bad_slot, 10, make_context())
        with self.assertRaises(ValueError):
            engine.evaluate_failure(3, -1, make_context())
        with self.assertRaises(TypeError):
            engine.evaluate_failure(3, 10, {"reference_ok": True})

        with self.assertRaises(ValueError):
            policies.PolicyEngine("P3", "C").evaluate_failure(
                3, 10, make_context(transfer_loss_fraction=D("1.1")))
        with self.assertRaises(ValueError):
            policies.PolicyEngine("P3", "C").evaluate_failure(
                3, 10, make_context(material=""))
        with self.assertRaises(TypeError):
            policies.PolicyEngine("P3", "C").evaluate_failure(
                3, 10, make_context(
                    sibling={"slot": 4, "closed": True}))
        with self.assertRaises(TypeError):
            policies.snapshot_power_loads("not a ledger")
        with self.assertRaises(ValueError):
            policies.PowerLoadSpec.from_value(
                {"load_id": "x", "workshop": "w", "start_hour": 2,
                 "end_hour": 2, "kw": 1})
        with self.assertRaises(ValueError):
            policies.PowerLoadSpec.from_value(
                {"load_id": "x", "workshop": "w", "start_hour": 0,
                 "end_hour": 2, "kw": 0})
        with self.assertRaises(ValueError):
            policies.PolicyLog().record_release_outcome(
                slot=0, time_hour=1, released=False, defective=False)
        with self.assertRaises(ValueError):
            policies.PolicyLog().record_release_outcome(
                slot=1, time_hour=-1, released=False, defective=False)

    def test_required_stock_unknown_kind_is_rejected(self):
        with self.assertRaises(ValueError):
            policies._required_stock("teleport", 8, "C", "standard")
        with self.assertRaises(ValueError):
            policies._candidate_loads("teleport", "P3", 3, D("0"), "C",
                                      "shared", D("215"))


if __name__ == "__main__":
    unittest.main()
