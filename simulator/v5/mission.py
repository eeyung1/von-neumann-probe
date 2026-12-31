"""Deterministic, offline V5 development missions with explicit synthetic inputs.

A workshop belongs to one parent. Its two disjoint shifts use local power
coordinates. Event and release timestamps are absolute hours. Costs are
booked at the end of a first attempt and reserved at the start of a recovery.
A failed or unverified intervention forfeits its entire reservation.
"""
from dataclasses import dataclass, field, asdict
from decimal import Decimal as D
from random import Random

from . import core, causes, policies

KIT = D("0.01")
BUILD = core.NOMINAL_BUILD_HOURS
WINDOW = core.WINDOW_HOURS
G2 = (3, 4, 5, 6)


@dataclass(frozen=True)
class Failure:
    hour: int | D = 1080
    delay: int | D | None = 0  # None means never detected

    def __post_init__(self):
        if not 0 <= D(str(self.hour)) <= WINDOW:
            raise ValueError("failure outside slot")
        if self.delay is not None and D(str(self.delay)) < 0:
            raise ValueError("negative detection delay")


@dataclass(frozen=True)
class Case:
    """One common draw or deterministic challenge, without future policy choices."""
    name: str = "development"
    run: int = 0
    failures: dict[int, Failure] = field(default_factory=dict)
    scope: str = "slot"
    outage: int = 7  # first generation lost, 7 means survives
    defects: tuple[int, ...] = ()
    false_accepts: tuple[int, ...] = ()
    false_rejects: tuple[int, ...] = ()
    missing_reference: tuple[int, ...] = ()
    bad_reference: tuple[int, ...] = ()
    unavailable: tuple[int, ...] = ()
    kit_slots: tuple[int, ...] = (3, 5)
    caps: tuple[int, ...] = (8, 4, 2)
    transit: int = 2
    dispatch_kwh: int = 1
    loss: int | D = 0
    recovery_ok: bool = True
    recovery_verified: bool = True

    def __post_init__(self):
        for group in (self.failures, self.defects, self.false_accepts,
                      self.false_rejects, self.missing_reference, self.bad_reference,
                      self.unavailable, self.kit_slots):
            for slot in group:
                core.node_for_slot(slot)
        if not 1 <= self.outage <= 7 or not set(self.kit_slots) <= set(G2):
            raise ValueError("invalid outage or kit position")
        if self.transit < 0 or self.dispatch_kwh < 0 or self.dispatch_kwh > self.transit * 25:
            raise ValueError("dispatch must fit the transport power and time envelope")
        if len(set(self.kit_slots)) != len(self.kit_slots):
            raise ValueError("duplicate kit reservation")


def allowed_children(slot, restricted):
    """Single first-child path for 4-log2(cap) levels, then binary."""
    children = core.children(slot)
    if restricted:
        root, cap = restricted
        if (slot == root or root in core.ancestors(slot)) and (
                core.generation(slot) < 6 - (cap.bit_length() - 1)):
            return children[:1]
    return children


def _check(case, slot, defective):
    """Deterministic checks with separately injected reference and vote errors."""
    params = causes.VerificationParameters(
        good_accept=int(slot not in case.false_rejects),
        defect_accept=int(slot in case.false_accepts),
        bad_reference_good_accept=0, bad_reference_defect_accept=1)
    return causes.assess_candidate(
        ground_truth_good=not defective, reference_mode="shared_bad",
        forced_reference_bad=slot in case.bad_reference, parameters=params,
        available=slot not in case.missing_reference, rng=Random(0))


class Mission:
    """One-use event simulation. Evaluator truth is never passed to the policy."""
    def __init__(self, policy, hardware, case, trace=True):
        self.engine = policies.PolicyEngine(policy, hardware)
        self.spec = core.hardware_budget(hardware)
        self.clock = core.EventClock()
        self.tree = core.AncestryLedger()
        self.case = case
        self.trace = trace
        self.events = []
        self.truth = []
        self.restricted = None
        self.failed = set()
        self.reached = set()
        self.bad = set()
        self.expired = set()
        self.missed = set()
        self.ledgers = {}
        self.refusals = []
        self.elapsed = D(0)
        self.completed = False
        self.capacity = 0
        self.detected = set()
        self.verified = False
        self.claim = None
        self.started = False

    def ledger(self, slot):
        parent = core.parent_slot(slot)
        if parent not in self.ledgers:
            ledger = core.ResourceLedger()
            for child in core.founder_children() if parent is None else core.children(parent):
                kit = KIT if child in self.case.kit_slots else D(0)
                ledger.register_slot(child, {"standard": D(100) - kit, "kit": kit})
            self.ledgers[parent] = ledger
        return self.ledgers[parent]

    def queue(self, slot, hour, kind, phase=core.PHASE_ALLOCATION):
        self.clock.schedule(core.slot_window(slot)[0] + hour, phase,
                            core.node_for_slot(slot), kind)

    def decide(self, slot, hour, ledger):
        balance = ledger.balance(slot)
        other = policies.sibling_slot(slot)
        sibling = None
        if other in ledger.released_stock:
            donor = ledger.balance(other)
            sibling = policies.SiblingState(
                other, closed=True, stock_released=True, mass_kg=donor["mass"],
                energy_kwh=donor["energy_kwh"], dispatch_energy_kwh=self.case.dispatch_kwh,
                compatible_materials=("kit",))
        ctx = policies.RecoveryContext(
            local_mass_kg=balance["mass"], local_energy_kwh=balance["energy_kwh"],
            consumed_mass_kg=balance["consumed_mass"],
            consumed_energy_kwh=balance["consumed_energy_kwh"],
            known_g1_loss=not all(self.tree.is_released(i) for i in (1, 2)),
            partial_material="kit", sibling=sibling, supported_caps=self.case.caps,
            transfer_loss_fraction=self.case.loss, transfer_transit_hours=self.case.transit,
            reference_ok=slot not in self.case.missing_reference, verification_ok=True,
            workshop=str(slot), existing_loads=policies.snapshot_power_loads(ledger.power))
        decision = self.engine.evaluate_failure(slot, hour, ctx)
        for option in decision.refused:
            self.refusals.append((slot, option.kind, option.cap, option.reasons))
        action = decision.selected
        if action is None:
            return decision.decline_reason
        self.claim = action
        if action.donor_slot is not None:
            # The parent workshop is idle between detection and delivery.
            # The closed donor pays the dispatch debit in this later shift.
            if action.dispatch_energy_kwh:
                ledger.power.add_load("dispatch", str(slot), hour, action.start_hour,
                                      action.dispatch_energy_kwh / self.case.transit, slot)
            ledger.create_transfer("g2", action.donor_slot, slot,
                                   mass=action.transfer_mass, energy=action.transfer_energy_kwh,
                                   dispatch_energy=action.dispatch_energy_kwh,
                                   loss_fraction=action.transfer_loss_fraction)
        self.queue(slot, action.start_hour, "intervene")
        return action.kind

    def handle(self, slot, hour, kind, ledger, record):
        case = self.case
        failure = case.failures.get(slot)
        if kind == "start":
            self.reached.add(slot)
            if slot in case.unavailable:
                self.missed.add(slot)
                return "unavailable"
            if failure and failure.hour == 0:
                return self.handle(slot, hour, "failure", ledger, record)
            if failure:
                self.queue(slot, D(str(failure.hour)), "failure", core.PHASE_CONSUMPTION)
            else:
                self.queue(slot, BUILD, "built", core.PHASE_CONSUMPTION)
            return "started"
        if kind in ("built", "failure"):
            duration = min(hour, BUILD)
            if duration == BUILD:
                ledger.record_build(slot, self.engine.hardware, workshop=str(slot))
            elif duration:
                mass = self.spec["build_mass_kg"] * duration / BUILD
                energy = self.spec["build_energy_kwh"] * duration / BUILD
                ledger.power.add_load(f"partial:{slot}", str(slot), 0, duration,
                                      energy / duration, slot)
                ledger.consume(slot, {"standard": mass}, energy)
                ledger.record_time(slot, 0, duration, label="failed build")
            record.update(duration_h=duration, kw=self.spec["build_energy_kwh"] / BUILD)
            if kind == "built":
                self.queue(slot, WINDOW, "check", core.PHASE_DELIVERY)
                return "awaiting release"
            self.failed.add(slot)
            if slot in G2:
                if failure.delay is None or hour + D(str(failure.delay)) > WINDOW:
                    self.expired.add(slot)
                    self.elapsed = max(self.elapsed, core.slot_window(slot)[1])
                else:
                    self.queue(slot, hour + D(str(failure.delay)), "detect")
            return "failed"
        if kind == "detect":
            self.detected.add(slot)
            previous = ledger.balance(policies.sibling_slot(slot)) if self.trace else None
            decision = self.decide(slot, hour, ledger)
            if self.trace and decision == "sibling_transfer_partial":
                donor = self.claim.donor_slot
                record.update(transfer_id="g2", donor=donor, donor_before=previous,
                              donor_after=ledger.balance(donor), duration_h=case.transit,
                              kw=self.claim.dispatch_energy_kwh / case.transit if case.transit else 0)

            record.update(observed_failure=True, decision=decision,
                          candidates=[asdict(c) for c in self.engine.log.decisions[-1].evaluations])
            if not self.engine.log.decisions[-1].selected and any(
                    "remaining time" in reason for _, _, _, reasons in self.refusals
                    for reason in reasons):
                self.expired.add(slot)
            return decision
        if kind == "intervene":
            a = self.claim
            if a.donor_slot is not None:
                delivery = ledger.deliver("g2")
                record.update(transfer_id="g2", donor=a.donor_slot, waste_kg=delivery.loss_mass,
                              waste_kwh=delivery.loss_energy_kwh)
                ledger.reconcile()
            if a.kind == "replacement":
                ledger.record_build(slot, self.engine.hardware, start_hour=hour,
                                    workshop=str(slot))
            else:
                ledger.schedule_repair(slot, hour, workshop=str(slot), mass=a.required_mass)
            record.update(duration_h=a.end_hour - hour, plan=asdict(a))
            self.queue(slot, a.end_hour, "recheck", core.PHASE_DELIVERY)
            return a.kind
        if kind not in ("check", "recheck"):
            raise ValueError(kind)
        repair = kind == "recheck"
        defective = slot in case.defects or (repair and not case.recovery_ok)
        checks = _check(case, slot, defective)
        verified = checks.dual_accept and (not repair or case.recovery_verified)
        release = ledger.release_decision(slot, verified=verified,
                                          checks_complete=checks.available,
                                          reference_ok=checks.available)["allowed"]
        record.update(votes=checks.votes, check_kwh=[15, 15], check_hours=[1.5, 1.5])
        if self.trace:
            self.truth.append(dict(slot=slot, defective=defective,
                                   bad_reference=slot in case.bad_reference))
        if not checks.available:
            self.missed.add(slot)
        if repair:
            self.completed = True
            self.verified = release and not defective
            self.engine.record_attempt_outcome(self.verified)
            if self.verified:
                self.capacity = self.claim.cap
            if release:
                self.restricted = slot, self.claim.cap
        if release:
            self.tree.release(slot, core.slot_window(slot)[0] + hour)
            if defective:
                self.bad.add(slot)
            ledger.release_stock(slot)
        self.engine.log.record_release_outcome(
            slot=slot, time_hour=hour, released=release, defective=defective,
            policy=self.engine.policy, hardware=self.engine.hardware)
        return "release" if release else "withhold"

    def run(self, depth=6):
        """Depth two returns the exact prefix for paired suffix evaluation."""
        if depth not in (2, 6) or self.started:
            raise ValueError("use a fresh mission with depth 2 or 6")
        self.started = True
        active = core.founder_children()
        for generation in range(1, depth + 1):
            if generation == self.case.outage:
                self.missed.update(active)
                if active:
                    self.elapsed = (generation - 1) * 2 * WINDOW
                    if self.trace:
                        self.events.append(dict(run=self.case.run, scenario=self.case.name,
                                                policy=self.engine.policy, hardware=self.engine.hardware,
                                                event="outage", cause_scope="generation",
                                                time_h=self.elapsed, missed=list(active),
                                                disposition="abort"))
                break
            for slot in active:
                self.queue(slot, 0, "start")
            for event in self.clock:
                slot = core.slot_for_node(event.node)
                ledger = self.ledger(slot)
                hour = event.time - core.slot_window(slot)[0]
                self.elapsed = max(self.elapsed, event.time)
                row = {}
                if self.trace:
                    row.update(run=self.case.run, scenario=self.case.name, policy=self.engine.policy,
                               hardware=self.engine.hardware, time_h=event.time, slot=slot,
                               parent=core.parent_slot(slot), event=event.kind,
                               workshop=core.parent_slot(slot) or 0,
                               cause_scope=self.case.scope, before=ledger.balance(slot))
                outcome = self.handle(slot, hour, event.kind, ledger, row)
                totals = ledger.reconcile()
                if self.trace:
                    row.update(after=ledger.balance(slot), disposition=outcome,
                               transit_kg=totals["in_transit_mass"],
                               transit_kwh=totals["in_transit_energy_kwh"])
                    self.events.append(row)
            active = tuple(child for s in active if self.tree.is_released(s)
                           for child in allowed_children(s, self.restricted))
        released = self.tree.released_slots()
        k = sum(s >= 63 and s not in self.bad for s in released)
        totals = [ledger.reconcile() for ledger in self.ledgers.values()]
        mass = sum(sum(t[key].values()) for t in totals for key in
                   ("consumed_mass", "waste_mass", "dispatched_mass"))
        energy = sum(t[key] for t in totals for key in
                     ("consumed_energy_kwh", "waste_energy_kwh", "dispatched_energy_kwh"))
        peak = max((self.ledger(s).power.peak_kw(str(s)) for s in self.reached), default=D(0))
        if self.elapsed > core.MISSION_DEADLINE_HOURS or peak > core.SHARED_SUPPLY_KW:
            raise ValueError("mission limit violated")
        eligible = (all(self.tree.is_released(i) for i in (1, 2))
                    and set(G2) <= self.reached - set(self.case.unavailable)
                    and len(self.failed.intersection(G2)) == 1)
        return dict(synthetic=True, policy=self.engine.policy, hardware=self.engine.hardware,
                    run=self.case.run, scenario=self.case.name, depth=depth,
                    K=k, B=bool(self.bad), H=True, J=(k >= 50 and not self.bad) if depth == 6 else None,
                    released=released, reachable_g6=sum(s >= 63 for s in self.reached),
                    defects=sorted(self.bad), missed=sorted(self.missed),
                    expired=sorted(self.expired), eligible=eligible, detected=bool(self.detected),
                    attempted=self.engine.attempted, completed=self.completed, capacity=self.capacity,
                    action=self.claim.kind if self.claim else None, refusals=self.refusals,
                    mass_kg=mass, energy_kwh=energy, peak_kw=peak, elapsed_h=self.elapsed,
                    reserved_kit_kg=KIT * len(self.case.kit_slots), assigned_kits=126,
                    events=self.events, truth=self.truth)
