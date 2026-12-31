"""V5 policy matrix and synthetic G2 recovery decision logic.

Every part, stock balance, transfer, loss, power load, timing figure and
hardware number used by this module's defaults and fixtures is a clearly
labelled synthetic accounting input.  Nothing here is a measured physical
parameter, an operational release interface or a physical reliability claim.

The module implements two related pieces of the frozen V5.0 protocol:

* the 3 hardware designs (A, B, C) crossed with the 7 policies (P0..P6),
  giving all 21 planned policy-hardware cells; and
* the single global G2 intervention decision, including ordered candidate
  evaluation (P6: local caps 8, 4, 2, then sibling transfer caps 8, 4, 2, then
  full replacement cap 16), refusal logging and separate defective-release
  logging.

Only the Python standard library is used.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation, localcontext
from typing import Any, Iterable, Mapping

from . import core

D = Decimal
ZERO = D("0")

SYNTHETIC_LABEL = (
    "synthetic accounting input; not a measured physical parameter or "
    "physical reliability claim"
)

HARDWARE_DESIGNS = ("A", "B", "C")
POLICY_IDS = ("P0", "P1", "P2", "P3", "P4", "P5", "P6")

# "P6: local partial repair, then sibling transfer, then full replacement."
PARTIAL_CAPS = (8, 4, 2)
REPLACEMENT_CAP = 16
G2_SLOTS = (3, 4, 5, 6)

# Synthetic V4-style spare kit and action assumptions.  These are accounting
# placeholders only; the restricted conformance specification is an open
# physical input in research/v5/study.json.
SYNTHETIC_REPAIR_KIT_MASS_KG = D("0.01")
SYNTHETIC_TRANSFER_MASS_CAP_KG = core.TRANSFER_MASS_CAP_KG
SYNTHETIC_TRANSFER_ENERGY_CAP_KWH = core.TRANSFER_ENERGY_CAP_KWH

POLICY_CONFIGS: dict[str, dict[str, Any]] = {
    "P0": {"protected_slots": 4, "response": "close"},
    "P1": {"protected_slots": 6, "response": "close"},
    "P2": {"protected_slots": 7, "response": "close"},
    "P3": {"protected_slots": 4, "response": "local_partial"},
    "P4": {"protected_slots": 4, "response": "replacement"},
    "P5": {"protected_slots": 4, "response": "local_then_sibling_partial"},
    "P6": {
        "protected_slots": 7,
        "response": "local_then_sibling_partial_then_replacement",
    },
}


def _dec(value: Any, name: str = "value") -> Decimal:
    if isinstance(value, bool):
        raise TypeError(f"{name} must be a number, not bool")
    if isinstance(value, Decimal):
        result = value
    elif isinstance(value, (int, float, str)):
        try:
            result = D(str(value))
        except InvalidOperation as exc:
            raise ValueError(f"{name} is not a decimal number") from exc
    else:
        raise TypeError(f"{name} must be numeric")
    if not result.is_finite():
        raise ValueError(f"{name} must be finite")
    return result


def _nonneg(value: Any, name: str = "value") -> Decimal:
    result = _dec(value, name)
    if result < ZERO:
        raise ValueError(f"{name} must be non-negative")
    return result


def _validate_slot(slot: Any, name: str = "slot") -> int:
    if type(slot) is not int or not 1 <= slot <= core.SLOT_COUNT:
        raise ValueError(f"{name} must be an integer in 1..{core.SLOT_COUNT}")
    return slot


def _validate_policy(policy: Any) -> str:
    if policy not in POLICY_CONFIGS:
        raise ValueError(f"Unknown policy {policy!r}")
    return policy


def _validate_hardware(hardware: Any) -> str:
    if hardware not in HARDWARE_DESIGNS:
        raise ValueError("hardware must be one of A, B or C")
    return hardware


def _validate_g2_slot(slot: Any) -> int:
    value = _validate_slot(slot, "failed_slot")
    if value not in G2_SLOTS:
        raise ValueError("G2 intervention applies only to G2 slots 3..6")
    return value


def sibling_slot(slot: int) -> int:
    """Return the other child slot of the same parent for G2 slots 3..6."""
    value = _validate_g2_slot(slot)
    pair = core.children(core.parent_slot(value))
    if len(pair) != 2:
        raise ValueError("G2 slot does not have exactly one sibling")
    return pair[1] if pair[0] == value else pair[0]


def _mass_map(value: Mapping[str, Any] | None,
              name: str = "mass") -> dict[str, Decimal]:
    if value is None:
        return {}
    if not isinstance(value, Mapping):
        raise TypeError(f"{name} must be a mapping of material class to kg")
    result: dict[str, Decimal] = {}
    for material, kg in value.items():
        if not isinstance(material, str) or not material:
            raise ValueError("material classes must be nonempty strings")
        amount = _nonneg(kg, f"{name}[{material}]")
        if amount > ZERO:
            result[material] = amount
    return result


def _map_total(values: Mapping[str, Decimal]) -> Decimal:
    return sum(values.values(), ZERO)


def _gross_up(need: Decimal, loss_fraction: Decimal) -> Decimal:
    """Smallest practical sent amount whose delivered remainder covers need."""
    if need == ZERO:
        return ZERO
    remaining = D("1") - loss_fraction
    if remaining <= ZERO:
        raise ValueError("total transfer loss cannot deliver positive stock")
    with localcontext() as ctx:
        ctx.prec = 50
        sent = need / remaining
        # Decimal division rounds; guard the delivered remainder upward.
        step = D(1).scaleb(-45)
        while sent * remaining < need:
            sent += step
        return +sent


@dataclass(frozen=True)
class PowerLoadSpec:
    """Normalized synthetic workshop load interval [start_hour, end_hour)."""

    load_id: str
    workshop: str
    start_hour: Decimal
    end_hour: Decimal
    kw: Decimal

    @classmethod
    def from_value(cls, value: Any) -> "PowerLoadSpec":
        if isinstance(value, Mapping):
            load_id = value["load_id"]
            workshop = value["workshop"]
            start = value["start_hour"]
            end = value["end_hour"]
            kw = value["kw"]
        else:
            load_id = getattr(value, "load_id")
            workshop = getattr(value, "workshop")
            start = getattr(value, "start_hour")
            end = getattr(value, "end_hour")
            kw = getattr(value, "kw")
        if not isinstance(load_id, str) or not load_id:
            raise ValueError("load_id must be a nonempty string")
        if not isinstance(workshop, str) or not workshop:
            raise ValueError("workshop must be a nonempty string")
        start_value = _nonneg(start, "start_hour")
        end_value = _nonneg(end, "end_hour")
        if end_value <= start_value:
            raise ValueError("load end_hour must be greater than start_hour")
        power = _dec(kw, "kw")
        if power <= ZERO:
            raise ValueError("load kw must be positive")
        return cls(load_id, workshop, start_value, end_value, power)


def snapshot_power_loads(power: core.PowerLedger) -> tuple[PowerLoadSpec, ...]:
    """Copy a core.PowerLedger's existing synthetic loads for a feasibility check."""
    if not isinstance(power, core.PowerLedger):
        raise TypeError("power must be a core.PowerLedger")
    loads = getattr(power, "_loads", {})
    return tuple(
        PowerLoadSpec(load.load_id, load.workshop, load.start_hour,
                      load.end_hour, load.kw)
        for load in sorted(loads.values(), key=lambda item: item.load_id)
    )


@dataclass(frozen=True)
class SiblingState:
    """Synthetic state of the other child slot of the same parent.

    Only a closed sibling with released residual stock may donate.  Committed
    stock is reserved for outstanding donor obligations and is never free to
    transfer.  All quantities are synthetic accounting fixtures.
    """

    slot: int
    closed: bool = False
    stock_released: bool = False
    mass_kg: Mapping[str, Any] = field(default_factory=dict)
    energy_kwh: Any = ZERO
    committed_mass_kg: Mapping[str, Any] = field(default_factory=dict)
    committed_energy_kwh: Any = ZERO
    outbound_mass_kg: Any = ZERO
    outbound_energy_kwh: Any = ZERO
    dispatch_mass_kg: Mapping[str, Any] = field(default_factory=dict)
    dispatch_energy_kwh: Any = ZERO
    compatible_materials: tuple[str, ...] | None = None


@dataclass(frozen=True)
class RecoveryContext:
    """Synthetic observations visible to the policy at a detected G2 failure.

    ``None`` for a mandatory balance, reference, verification or supply limit
    means the limit is unknown, which blocks intervention.  Explicit unknown
    mandatory limits can also be named in ``unknown_limits``.  The policy sees
    only these reported balances and flags, never hidden damage or future
    outcomes.
    """

    local_mass_kg: Mapping[str, Any] | None = None
    local_energy_kwh: Any | None = None
    reference_ok: bool | None = None
    verification_ok: bool | None = None
    consumed_mass_kg: Mapping[str, Any] = field(default_factory=dict)
    consumed_energy_kwh: Any = ZERO
    recipient_inbound_mass_kg: Any = ZERO
    recipient_inbound_energy_kwh: Any = ZERO
    sibling: SiblingState | None = None
    known_g1_loss: bool = False
    workshop: str = "shared"
    shared_supply_kw: Any | None = core.SHARED_SUPPLY_KW
    workshop_caps_kw: Mapping[str, Any] | None = None
    existing_loads: Iterable[Any] = ()
    material: str = "standard"
    partial_material: str | None = None
    unknown_limits: tuple[str, ...] = ()
    supported_caps: tuple[int, ...] = PARTIAL_CAPS
    transfer_loss_fraction: Any = ZERO
    transfer_transit_hours: Any = ZERO


@dataclass(frozen=True)
class CandidateEvaluation:
    """One ordered candidate considered at the single G2 evaluation."""

    kind: str
    cap: int | None
    feasible: bool
    reasons: tuple[str, ...] = ()

    @property
    def restored_capacity(self) -> int | None:
        return self.cap


@dataclass(frozen=True)
class SelectedAction:
    """The single selected G2 intervention, with planned synthetic draws."""

    policy: str
    hardware: str
    failed_slot: int
    kind: str
    cap: int
    restored_capacity: int
    detected_hour: Decimal
    start_hour: Decimal
    end_hour: Decimal
    required_mass: dict[str, Decimal]
    required_energy_kwh: Decimal
    donor_slot: int | None = None
    transfer_mass: dict[str, Decimal] = field(default_factory=dict)
    transfer_energy_kwh: Decimal = ZERO
    transfer_loss_fraction: Decimal = ZERO
    dispatch_mass: dict[str, Decimal] = field(default_factory=dict)
    dispatch_energy_kwh: Decimal = ZERO
    power_loads: tuple[PowerLoadSpec, ...] = ()
    workshop: str = "shared"
    synthetic: bool = True


@dataclass(frozen=True)
class Decision:
    """Result of one detected G2 failure evaluation."""

    policy: str
    hardware: str
    failed_slot: int
    detected_hour: Decimal
    consumed_opportunity: bool
    evaluations: tuple[CandidateEvaluation, ...]
    selected: SelectedAction | None = None
    decline_reason: str | None = None
    synthetic: bool = True

    @property
    def refused(self) -> tuple[CandidateEvaluation, ...]:
        return tuple(item for item in self.evaluations if not item.feasible)


@dataclass(frozen=True)
class RefusalRecord:
    """A refusal logged separately from any defective release."""

    category: str
    policy: str
    hardware: str
    slot: int
    time_hour: Decimal | None
    action_kind: str | None
    cap: int | None
    reasons: tuple[str, ...]
    synthetic: bool = True


@dataclass(frozen=True)
class DefectiveRelease:
    """A false acceptance (released candidate that is actually defective)."""

    policy: str
    hardware: str
    slot: int
    time_hour: Decimal | None
    reason: str
    synthetic: bool = True


class PolicyLog:
    """Separate ledgers for refusals and defective releases."""

    def __init__(self) -> None:
        self.decisions: list[Decision] = []
        self.refusals: list[RefusalRecord] = []
        self.defective_releases: list[DefectiveRelease] = []

    def record_decision(self, decision: Decision) -> None:
        self.decisions.append(decision)
        for evaluation in decision.evaluations:
            if not evaluation.feasible:
                self.refusals.append(RefusalRecord(
                    category="infeasible_action",
                    policy=decision.policy,
                    hardware=decision.hardware,
                    slot=decision.failed_slot,
                    time_hour=decision.detected_hour,
                    action_kind=evaluation.kind,
                    cap=evaluation.cap,
                    reasons=evaluation.reasons,
                ))

    def record_release_outcome(
        self,
        *,
        slot: int,
        time_hour: Any | None,
        released: bool,
        defective: bool,
        policy: str = "",
        hardware: str = "",
        reason: str | None = None,
    ) -> None:
        """Log a release refusal or a defective release, never both.

        A refused good candidate is a refusal.  A released defective probe is
        a defective release (false acceptance).  A caught bad candidate that
        is refused is also a refusal, not a defective release.
        """
        slot_value = _validate_slot(slot)
        when = None if time_hour is None else _nonneg(time_hour, "time_hour")
        if released and defective:
            self.defective_releases.append(DefectiveRelease(
                policy=policy,
                hardware=hardware,
                slot=slot_value,
                time_hour=when,
                reason=reason or "false acceptance: released candidate defective",
            ))
            return
        if not released:
            self.refusals.append(RefusalRecord(
                category="release_refusal",
                policy=policy,
                hardware=hardware,
                slot=slot_value,
                time_hour=when,
                action_kind=None,
                cap=None,
                reasons=(reason or "good candidate refused for release",),
            ))

    def refusal_count(self) -> int:
        return len(self.refusals)

    def defective_release_count(self) -> int:
        return len(self.defective_releases)


def candidate_sequence(policy: str) -> tuple[tuple[str, int], ...]:
    """Ordered (kind, cap) candidates a policy may evaluate at a G2 failure."""
    name = _validate_policy(policy)
    response = POLICY_CONFIGS[name]["response"]
    if response == "close":
        return ()
    local = tuple(("local_partial", cap) for cap in PARTIAL_CAPS)
    if response == "local_partial":
        return local
    if response == "replacement":
        return (("replacement", REPLACEMENT_CAP),)
    sibling = tuple(("sibling_transfer_partial", cap) for cap in PARTIAL_CAPS)
    if response == "local_then_sibling_partial":
        return local + sibling
    if response == "local_then_sibling_partial_then_replacement":
        return local + sibling + (("replacement", REPLACEMENT_CAP),)
    raise ValueError(f"Unsupported policy response {response!r}")


def policy_hardware_matrix() -> tuple[dict[str, Any], ...]:
    """Return all 21 synthetic policy-hardware cells in stable order."""
    cells = []
    for policy in POLICY_IDS:
        config = POLICY_CONFIGS[policy]
        for hardware in HARDWARE_DESIGNS:
            budget = core.hardware_budget(hardware)
            cells.append({
                "policy": policy,
                "hardware": hardware,
                "protected_slots": config["protected_slots"],
                "response": config["response"],
                "candidate_actions": candidate_sequence(policy),
                "isolated_repair_cycles": budget["cycles"],
                "build_mass_kg": budget["build_mass_kg"],
                "build_energy_kwh": budget["build_energy_kwh"],
                "synthetic": True,
            })
    return tuple(cells)


def _required_stock(kind: str, cap: int, hardware: str,
                    material: str) -> tuple[dict[str, Decimal], Decimal]:
    if kind in ("local_partial", "sibling_transfer_partial"):
        return {material: SYNTHETIC_REPAIR_KIT_MASS_KG}, core.REPAIR_KWH
    if kind == "replacement":
        if cap != REPLACEMENT_CAP:
            raise ValueError("replacement restores capacity 16")
        budget = core.hardware_budget(hardware)
        return {material: budget["build_mass_kg"]}, budget["build_energy_kwh"]
    raise ValueError(f"Unknown action kind {kind!r}")


def _candidate_loads(kind: str, policy: str, slot: int, start: Decimal,
                     hardware: str, workshop: str,
                     required_energy: Decimal) -> tuple[PowerLoadSpec, ...]:
    loads = []
    if kind in ("local_partial", "sibling_transfer_partial"):
        offset = ZERO
        for index, (_kwh, duration, kw) in enumerate(core.REPAIR_STAGES):
            stage_start = start + offset
            stage_end = stage_start + duration
            loads.append(PowerLoadSpec(
                load_id=f"policy:{policy}:slot{slot}:stage{index}",
                workshop=workshop,
                start_hour=stage_start,
                end_hour=stage_end,
                kw=kw,
            ))
            offset += duration
        return tuple(loads)
    if kind == "replacement":
        # Synthetic uniform build load; only the shared peak cap is checked.
        kw = required_energy / core.NOMINAL_BUILD_HOURS
        end = start + core.NOMINAL_BUILD_HOURS
        return (PowerLoadSpec(
            load_id=f"policy:{policy}:slot{slot}:replacement",
            workshop=workshop,
            start_hour=start,
            end_hour=end,
            kw=kw,
        ),)
    raise ValueError(f"Unknown action kind {kind!r}")


def _peak_check(candidate_loads: tuple[PowerLoadSpec, ...],
                existing_loads: Iterable[Any], workshop: str,
                capacity: Decimal) -> list[str]:
    reasons: list[str] = []
    normalized = [PowerLoadSpec.from_value(load) for load in existing_loads]
    relevant = [load for load in normalized if load.workshop == workshop]
    for load in candidate_loads:
        if load.kw > capacity:
            reasons.append(
                f"peak power {load.kw} kW exceeds {workshop} cap {capacity} kW")
    all_loads = relevant + list(candidate_loads)
    points = sorted({
        point
        for load in all_loads
        for point in (load.start_hour, load.end_hour)
    })
    for left, right in zip(points, points[1:]):
        if left >= right:
            continue
        midpoint = (left + right) / 2
        total = sum((load.kw for load in all_loads
                     if load.start_hour <= midpoint < load.end_hour), ZERO)
        if total > capacity:
            reasons.append(
                f"peak power {total} kW exceeds {workshop} cap {capacity} kW "
                f"during [{left}, {right})")
            break
    return reasons


class PolicyEngine:
    """Stateful single-opportunity G2 policy decision engine.

    One global G2 opportunity is consumed at the first detected G2 failure
    evaluation, including a decision to decline or a close policy.  A selected
    attempt is never escalated to another action after it fails.
    """

    def __init__(self, policy: str, hardware: str) -> None:
        self.policy = _validate_policy(policy)
        self.hardware = _validate_hardware(hardware)
        self.log = PolicyLog()
        self._opportunity_consumed = False
        self._attempted = False
        self._attempt_result: bool | None = None
        self._selected_actions: list[SelectedAction] = []

    @property
    def opportunity_consumed(self) -> bool:
        return self._opportunity_consumed

    @property
    def attempted(self) -> bool:
        return self._attempted

    @property
    def attempt_result(self) -> bool | None:
        return self._attempt_result

    @property
    def selected_actions(self) -> tuple[SelectedAction, ...]:
        return tuple(self._selected_actions)

    def _decline(self, slot: int, detected_hour: Decimal, consumed: bool,
                 reason: str) -> Decision:
        decision = Decision(
            policy=self.policy,
            hardware=self.hardware,
            failed_slot=slot,
            detected_hour=detected_hour,
            consumed_opportunity=consumed,
            evaluations=(),
            selected=None,
            decline_reason=reason,
        )
        self.log.record_decision(decision)
        return decision

    def evaluate_failure(self, failed_slot: int, detected_hour: Any,
                         context: RecoveryContext) -> Decision:
        """Evaluate the one global G2 intervention at the first detected failure."""
        slot = _validate_g2_slot(failed_slot)
        when = _nonneg(detected_hour, "detected_hour")
        if not isinstance(context, RecoveryContext):
            raise TypeError("context must be a RecoveryContext")
        if self._attempted and self._attempt_result is not None:
            return self._decline(
                slot, when, False,
                "no post-attempt escalation: intervention already attempted")
        if self._opportunity_consumed:
            return self._decline(
                slot, when, False,
                "global G2 opportunity already consumed")
        self._opportunity_consumed = True
        if context.known_g1_loss:
            return self._decline(
                slot, when, True, "known G1 loss: no intervention")
        if POLICY_CONFIGS[self.policy]["response"] == "close":
            return self._decline(
                slot, when, True, "policy response closes failed branch")

        evaluations: list[CandidateEvaluation] = []
        selected: SelectedAction | None = None
        for kind, cap in candidate_sequence(self.policy):
            feasible, reasons, action = self._evaluate_candidate(
                slot, when, kind, cap, context)
            evaluations.append(CandidateEvaluation(
                kind=kind, cap=cap, feasible=feasible,
                reasons=tuple(reasons) if not feasible else ()))
            if feasible:
                selected = action
                break
        if selected is not None:
            self._attempted = True
            self._selected_actions.append(selected)
            decline_reason = None
        else:
            decline_reason = "no feasible action; global opportunity closed"
        decision = Decision(
            policy=self.policy,
            hardware=self.hardware,
            failed_slot=slot,
            detected_hour=when,
            consumed_opportunity=True,
            evaluations=tuple(evaluations),
            selected=selected,
            decline_reason=decline_reason,
        )
        self.log.record_decision(decision)
        return decision

    def evaluate_detected_failures(
        self,
        failures: Iterable[Any],
    ) -> tuple[Decision, ...]:
        """Resolve simultaneous detected failures in (hour, ascending slot) order."""
        rows = []
        for item in failures:
            if isinstance(item, Mapping):
                slot = item["slot"]
                hour = item["detected_hour"]
                context = item["context"]
            else:
                slot, hour, context = item
            slot_value = _validate_g2_slot(slot)
            hour_value = _nonneg(hour, "detected_hour")
            if not isinstance(context, RecoveryContext):
                raise TypeError("context must be a RecoveryContext")
            rows.append((hour_value, slot_value, context))
        rows.sort(key=lambda row: (row[0], row[1]))
        return tuple(
            self.evaluate_failure(slot, hour, context)
            for hour, slot, context in rows)

    def record_attempt_outcome(self, success: bool) -> None:
        """Record the outcome of the selected attempt without enabling escalation."""
        if not self._attempted:
            raise ValueError("no intervention attempt has been selected")
        if not isinstance(success, bool):
            raise TypeError("success must be bool")
        self._attempt_result = success

    def _evaluate_candidate(
        self,
        failed_slot: int,
        detected_hour: Decimal,
        kind: str,
        cap: int,
        context: RecoveryContext,
    ) -> tuple[bool, list[str], SelectedAction | None]:
        reasons: list[str] = []
        material = context.material
        if kind != "replacement" and context.partial_material is not None:
            material = context.partial_material
        if not isinstance(material, str) or not material:
            raise ValueError("material must be a nonempty string")
        if not isinstance(context.workshop, str) or not context.workshop:
            raise ValueError("workshop must be a nonempty string")
        loss = _nonneg(context.transfer_loss_fraction, "transfer_loss_fraction")
        if loss > D("1"):
            raise ValueError("transfer_loss_fraction must be in [0, 1]")
        transit = _nonneg(context.transfer_transit_hours,
                          "transfer_transit_hours")
        consumed_mass = _mass_map(context.consumed_mass_kg, "consumed_mass_kg")
        consumed_energy = _nonneg(context.consumed_energy_kwh,
                                  "consumed_energy_kwh")
        inbound_mass = _nonneg(context.recipient_inbound_mass_kg,
                               "recipient_inbound_mass_kg")
        inbound_energy = _nonneg(context.recipient_inbound_energy_kwh,
                                 "recipient_inbound_energy_kwh")
        sibling = context.sibling
        if sibling is not None and not isinstance(sibling, SiblingState):
            raise TypeError("sibling must be a SiblingState or None")

        if context.unknown_limits:
            for name in context.unknown_limits:
                reasons.append(f"unknown mandatory limit: {name}")

        # Independent reference and verification checks.
        if context.reference_ok is None:
            reasons.append("unknown mandatory limit: independent reference")
        elif not context.reference_ok:
            reasons.append("independent reference unavailable")
        if context.verification_ok is None:
            reasons.append("unknown mandatory limit: verification")
        elif not context.verification_ok:
            reasons.append("verification unavailable")

        # Restricted specifications are synthetic placeholders; an undeclared
        # cap is unsupported rather than silently assumed.
        if kind in ("local_partial", "sibling_transfer_partial"):
            if cap not in context.supported_caps:
                reasons.append(
                    f"unsupported restricted specification for cap {cap}")

        required_mass, required_energy = _required_stock(
            kind, cap, self.hardware, material)

        # Time check: repair cycle includes its verification; transfer transit
        # and overhead are charged exactly once before the repair starts.
        if kind in ("local_partial", "sibling_transfer_partial"):
            start = detected_hour + (transit if kind == "sibling_transfer_partial" else ZERO)
            end = start + core.REPAIR_HOURS
            if end > core.WINDOW_HOURS:
                reasons.append(
                    f"remaining time insufficient: ends at {end} h after "
                    f"{core.WINDOW_HOURS} h slot deadline")
        else:
            start = detected_hour
            end = start + core.NOMINAL_BUILD_HOURS
            if end > core.WINDOW_HOURS:
                reasons.append(
                    f"remaining time insufficient for full replacement: ends "
                    f"at {end} h after {core.WINDOW_HOURS} h slot deadline")

        # Stock check from reported local balances.
        unknown_stock = False
        if context.local_mass_kg is None:
            reasons.append("unknown mandatory limit: local stock mass")
            local_mass: dict[str, Decimal] = {}
            unknown_stock = True
        else:
            local_mass = _mass_map(context.local_mass_kg, "local_mass_kg")
        if context.local_energy_kwh is None:
            reasons.append("unknown mandatory limit: local stock energy")
            local_energy = ZERO
            unknown_stock = True
        else:
            local_energy = _nonneg(context.local_energy_kwh,
                                   "local_energy_kwh")

        mass_gap = {
            name: max(ZERO, needed - local_mass.get(name, ZERO))
            for name, needed in required_mass.items()
        }
        energy_gap = max(ZERO, required_energy - local_energy)
        transfer_mass: dict[str, Decimal] = {}
        transfer_energy = ZERO
        dispatch_mass: dict[str, Decimal] = {}
        dispatch_energy = ZERO
        donor_slot: int | None = None

        if kind in ("local_partial", "replacement"):
            if not unknown_stock:
                for name, needed in required_mass.items():
                    if local_mass.get(name, ZERO) < needed:
                        reasons.append(
                            f"insufficient local stock for material {name!r}")
                if local_energy < required_energy:
                    reasons.append("insufficient local stock energy")
        elif kind == "sibling_transfer_partial":
            mass_needed = any(value > ZERO for value in mass_gap.values())
            energy_needed = energy_gap > ZERO
            if mass_needed or energy_needed:
                if loss >= D("1"):
                    reasons.append("total transfer loss cannot deliver stock")
                expected_sibling = sibling_slot(failed_slot)
                if sibling is None:
                    reasons.append("closed sibling donor unavailable")
                else:
                    if sibling.slot != expected_sibling:
                        reasons.append(
                            f"slot {sibling.slot} is not the closed sibling "
                            f"{expected_sibling} of failed slot {failed_slot}")
                    if expected_sibling > failed_slot:
                        reasons.append("future second child cannot donate")
                    if not sibling.closed:
                        reasons.append(
                            f"sibling slot {sibling.slot} is not closed")
                    if not sibling.stock_released:
                        reasons.append(
                            f"sibling slot {sibling.slot} stock not released")
                    if sibling.compatible_materials is not None:
                        incompatible = sorted(
                            {k for k, gap in mass_gap.items() if gap > ZERO}
                            - set(sibling.compatible_materials))
                        if incompatible:
                            reasons.append(
                                f"incompatible donor material(s): "
                                f"{', '.join(incompatible)}")
                    donor_mass = _mass_map(sibling.mass_kg, "sibling.mass_kg")
                    donor_energy = _nonneg(sibling.energy_kwh,
                                           "sibling.energy_kwh")
                    committed_mass = _mass_map(sibling.committed_mass_kg,
                                               "sibling.committed_mass_kg")
                    committed_energy = _nonneg(
                        sibling.committed_energy_kwh,
                        "sibling.committed_energy_kwh")
                    outbound_mass = _nonneg(sibling.outbound_mass_kg,
                                            "sibling.outbound_mass_kg")
                    outbound_energy = _nonneg(sibling.outbound_energy_kwh,
                                              "sibling.outbound_energy_kwh")
                    dispatch_mass = _mass_map(sibling.dispatch_mass_kg,
                                              "sibling.dispatch_mass_kg")
                    dispatch_energy = _nonneg(sibling.dispatch_energy_kwh,
                                              "sibling.dispatch_energy_kwh")
                    if loss < D("1"):
                        transfer_mass = {
                            name: _gross_up(gap, loss)
                            for name, gap in mass_gap.items() if gap > ZERO
                        }
                        transfer_energy = _gross_up(energy_gap, loss) if energy_needed else ZERO
                    sent_mass_total = _map_total(transfer_mass)
                    if sent_mass_total > ZERO:
                        if sent_mass_total + outbound_mass > SYNTHETIC_TRANSFER_MASS_CAP_KG:
                            reasons.append(
                                "transfer exceeds donor lifetime outbound mass cap")
                        if sent_mass_total + inbound_mass > SYNTHETIC_TRANSFER_MASS_CAP_KG:
                            reasons.append(
                                "transfer exceeds recipient lifetime inbound mass cap")
                    # Dispatch consumes stock even for a different material
                    # class or a shipment with no energy in its payload.
                    for name in sorted(transfer_mass.keys() | dispatch_mass.keys()):
                        free = donor_mass.get(name, ZERO) - committed_mass.get(name, ZERO)
                        cost = transfer_mass.get(name, ZERO) + dispatch_mass.get(name, ZERO)
                        if free < cost:
                            reasons.append(f"insufficient free donor stock for material {name!r}")
                    if transfer_energy > ZERO:
                        if transfer_energy + outbound_energy > SYNTHETIC_TRANSFER_ENERGY_CAP_KWH:
                            reasons.append(
                                "transfer exceeds donor lifetime outbound energy cap")
                        if transfer_energy + inbound_energy > SYNTHETIC_TRANSFER_ENERGY_CAP_KWH:
                            reasons.append(
                                "transfer exceeds recipient lifetime inbound energy cap")
                    if donor_energy - committed_energy < transfer_energy + dispatch_energy:
                        reasons.append("insufficient free donor stock energy")
                    donor_slot = sibling.slot
            else:
                # Optional transfer: local stock already covers the repair.
                donor_slot = None

        # Cumulative per-slot 100 kg / 20,000 kWh limits cannot be enlarged by
        # incoming stock.
        if (_map_total(consumed_mass) + _map_total(required_mass)
                > core.SLOT_MASS_KG):
            reasons.append("cumulative mass would exceed 100 kg slot limit")
        if consumed_energy + required_energy > core.SLOT_ENERGY_KWH:
            reasons.append(
                "cumulative energy would exceed 20000 kWh slot limit")

        # Peak power check against the shared workshop supply.
        capacity: Decimal | None
        if context.shared_supply_kw is None:
            reasons.append("unknown mandatory limit: shared peak power cap")
            capacity = None
        else:
            capacity = _nonneg(context.shared_supply_kw, "shared_supply_kw")
            if capacity <= ZERO:
                raise ValueError("shared_supply_kw must be positive")
            workshop_caps = context.workshop_caps_kw or {}
            if context.workshop in workshop_caps:
                capacity = _nonneg(workshop_caps[context.workshop],
                                   "workshop cap")
        loads = _candidate_loads(
            kind, self.policy, failed_slot, start, self.hardware,
            context.workshop, required_energy)
        if capacity is None:
            load_reasons: list[str] = []
        else:
            load_reasons = _peak_check(
                loads, context.existing_loads, context.workshop, capacity)
            reasons.extend(load_reasons)

        if reasons:
            return False, reasons, None
        action = SelectedAction(
            policy=self.policy,
            hardware=self.hardware,
            failed_slot=failed_slot,
            kind=kind,
            cap=cap,
            restored_capacity=cap,
            detected_hour=detected_hour,
            start_hour=start,
            end_hour=end,
            required_mass=dict(required_mass),
            required_energy_kwh=required_energy,
            donor_slot=donor_slot,
            transfer_mass=dict(transfer_mass),
            transfer_energy_kwh=transfer_energy,
            transfer_loss_fraction=loss,
            dispatch_mass=dict(dispatch_mass),
            dispatch_energy_kwh=dispatch_energy,
            power_loads=loads,
            workshop=context.workshop,
        )
        return True, [], action
