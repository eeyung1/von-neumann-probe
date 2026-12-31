"""V5.1 event clock, ancestry topology and synthetic resource ledger.

All values, fixtures and examples in this module are synthetic accounting
inputs unless an external measurement is explicitly cited.  This module has
no device, network or operational release interface; a numerical pass is not
a physical reliability claim.

The event clock enforces the V5 same-timestamp order:
consumption/failure first, then delivery/check/release, then allocation,
with remaining ties broken by node ID.  The resource ledger tracks mass by
material class, energy, time, transfers, stock in transit and waste using
exact decimal arithmetic.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from heapq import heappop, heappush
from itertools import count
from typing import Any, Iterable, Mapping

D = Decimal
ZERO = D("0")

FOUNDER_NODE = 1
SLOT_COUNT = 126
TREE_DEPTH = 6
MAX_NODE = 127

SLOT_MASS_KG = D("100")
SLOT_ENERGY_KWH = D("20000")
WINDOW_HOURS = D("1200")
MISSION_DEADLINE_HOURS = D("14400")
TRANSFER_MASS_CAP_KG = D("30")
TRANSFER_ENERGY_CAP_KWH = D("6000")
SHARED_SUPPLY_KW = D("25")
REPAIR_KWH = D("215")
REPAIR_HOURS = D("16.4")
LATEST_REPAIR_START_HOURS = WINDOW_HOURS - REPAIR_HOURS  # 1183.6 h
NOMINAL_BUILD_HOURS = D("1080")
LATEST_FULL_RESTART_HOURS = WINDOW_HOURS - NOMINAL_BUILD_HOURS  # 120 h

# V4 repair stage inputs: (energy kWh, nominal duration h).  Durations are
# stretched where required to respect the 25 kW shared supply limit.
REPAIR_STAGE_INPUT = (
    (D("2"), D("1")),
    (D("8"), D("2")),
    (D("15"), D("4")),
    (D("160"), D("6")),
    (D("30"), D("3")),
)


def _repair_stages(cap_kw: Decimal = SHARED_SUPPLY_KW) -> tuple[tuple[Decimal, Decimal, Decimal], ...]:
    stages = []
    for kwh, nominal_hours in REPAIR_STAGE_INPUT:
        duration = max(nominal_hours, kwh / cap_kw)
        stages.append((kwh, duration, kwh / duration))
    return tuple(stages)


REPAIR_STAGES = _repair_stages()

# Synthetic analytical hardware inputs from BLUEPRINT_V5 section 4 (table of
# nominal build mass, energy left after build, cycles and remaining time).
HARDWARE = {
    "A": {"mass_kg": D("99.98"), "energy_left_kwh": D("1627.78")},
    "B": {"mass_kg": D("95.00"), "energy_left_kwh": D("691.54")},
    "C": {"mass_kg": D("97.50"), "energy_left_kwh": D("1161.54")},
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


def _positive(value: Any, name: str = "value") -> Decimal:
    result = _dec(value, name)
    if result <= ZERO:
        raise ValueError(f"{name} must be positive")
    return result


def _mass_map(mass: Mapping[str, Any] | None) -> dict[str, Decimal]:
    if mass is None:
        return {}
    if not isinstance(mass, Mapping):
        raise TypeError("mass must be a mapping of material class to kg")
    result: dict[str, Decimal] = {}
    for material, kg in mass.items():
        if not isinstance(material, str) or not material:
            raise ValueError("material classes must be nonempty strings")
        amount = _nonneg(kg, f"mass[{material}]")
        if amount > ZERO:
            result[material] = amount
    return result


def _add_map(target: dict[str, Decimal], source: Mapping[str, Decimal]) -> None:
    for key, value in source.items():
        total = target.get(key, ZERO) + value
        if total == ZERO:
            target.pop(key, None)
        else:
            target[key] = total


def _sub_map(target: dict[str, Decimal], source: Mapping[str, Decimal]) -> None:
    for key, value in source.items():
        remaining = target.get(key, ZERO) - value
        if remaining < ZERO:
            raise ValueError(f"insufficient mass for material {key!r}")
        if remaining == ZERO:
            target.pop(key, None)
        else:
            target[key] = remaining


def _add_to_map(target: dict[str, Decimal], key: str, value: Decimal) -> None:
    total = target.get(key, ZERO) + value
    if total == ZERO:
        target.pop(key, None)
    else:
        target[key] = total


def _map_total(mapping: Mapping[str, Decimal]) -> Decimal:
    return sum(mapping.values(), ZERO)


# ---------------------------------------------------------------------------
# Fixed binary tree topology: slots 1..126 map to nodes 2..127.
# ---------------------------------------------------------------------------


def _validate_slot(slot: int, name: str = "slot") -> int:
    if type(slot) is not int or not 1 <= slot <= SLOT_COUNT:
        raise ValueError(f"{name} must be an integer in 1..{SLOT_COUNT}")
    return slot


def _validate_node(node: int, name: str = "node") -> int:
    if type(node) is not int or not 1 <= node <= MAX_NODE:
        raise ValueError(f"{name} must be an integer in 1..{MAX_NODE}")
    return node


def slot_for_node(node: int) -> int:
    """Return the breadth-first slot 1..126 for node 2..127."""
    _validate_node(node)
    if node == FOUNDER_NODE:
        raise ValueError("the founder is node 1 and has no slot")
    return node - 1


def node_for_slot(slot: int) -> int:
    """Return the tree node 2..127 for breadth-first slot 1..126."""
    return _validate_slot(slot) + 1


def generation(slot: int) -> int:
    """Generation 1..6 of a slot (G1 slots 1..2, G6 slots 63..126)."""
    return node_for_slot(slot).bit_length() - 1


def parent_slot(slot: int) -> int | None:
    """Direct parent slot, or None when the founder is the parent."""
    node = node_for_slot(slot)
    parent_node = node // 2
    if parent_node == FOUNDER_NODE:
        return None
    return parent_node - 1


def ancestors(slot: int) -> tuple[int, ...]:
    """Root-most to direct-parent ancestor slots, founder excluded."""
    _validate_slot(slot)
    path: list[int] = []
    node = (slot + 1) // 2
    while node != FOUNDER_NODE:
        path.append(node - 1)
        node //= 2
    path.reverse()
    return tuple(path)


def children(slot: int) -> tuple[int, ...]:
    """Assigned child slots of a non-founder slot (empty at G6)."""
    node = node_for_slot(slot)
    result = []
    for child_node in (2 * node, 2 * node + 1):
        if child_node <= MAX_NODE:
            result.append(child_node - 1)
    return tuple(result)


def founder_children() -> tuple[int, int]:
    return (1, 2)


def generation_slots(generation_number: int) -> tuple[int, ...]:
    if type(generation_number) is not int or not 1 <= generation_number <= TREE_DEPTH:
        raise ValueError(f"generation must be an integer in 1..{TREE_DEPTH}")
    return tuple(slot for slot in range(1, SLOT_COUNT + 1)
                 if generation(slot) == generation_number)


def nominal_energy_left_kwh(mass_kg: Any) -> Decimal:
    """Synthetic V5 analytical formula: 1627.78 - 188 * (99.98 - w)."""
    mass = _dec(mass_kg, "mass_kg")
    if not ZERO < mass <= D("99.98"):
        raise ValueError("mass_kg must be in (0, 99.98]")
    return D("1627.78") - D("188") * (D("99.98") - mass)


def hardware_budget(design: str) -> dict[str, Any]:
    """Return synthetic build figures and isolated repair capacity for A/B/C."""
    if design not in HARDWARE:
        raise ValueError("design must be one of A, B or C")
    mass = HARDWARE[design]["mass_kg"]
    left_kwh = HARDWARE[design]["energy_left_kwh"]
    if nominal_energy_left_kwh(mass) != left_kwh:
        raise ValueError("hardware table and formula disagree")
    built_kwh = SLOT_ENERGY_KWH - left_kwh
    slack_hours = WINDOW_HOURS - NOMINAL_BUILD_HOURS
    cycles = int(min(left_kwh // REPAIR_KWH, slack_hours // REPAIR_HOURS))
    return {
        "design": design,
        "build_mass_kg": mass,
        "build_energy_kwh": built_kwh,
        "energy_left_kwh": left_kwh,
        "mass_left_kg": SLOT_MASS_KG - mass,
        "slack_hours": slack_hours,
        "cycles": cycles,
        "remaining_kwh": left_kwh - cycles * REPAIR_KWH,
        "remaining_hours": slack_hours - cycles * REPAIR_HOURS,
    }


# ---------------------------------------------------------------------------
# Event clock
# ---------------------------------------------------------------------------

PHASE_CONSUMPTION = 0  # consumption, failures and outages
PHASE_DELIVERY = 1     # deliveries, completed checks and releases
PHASE_ALLOCATION = 2   # new allocations
PHASE_NAMES = {
    PHASE_CONSUMPTION: "consumption/failure",
    PHASE_DELIVERY: "delivery/check/release",
    PHASE_ALLOCATION: "allocation",
}
PHASE_ORDER = (PHASE_CONSUMPTION, PHASE_DELIVERY, PHASE_ALLOCATION)


@dataclass(frozen=True)
class Event:
    time: Decimal
    phase: int
    node: int
    kind: str
    data: Mapping[str, Any] | None = None
    sequence: int = 0


class EventClock:
    """Priority clock ordered by (time, phase, node ID, insertion order)."""

    def __init__(self) -> None:
        self._heap: list[tuple[tuple[Decimal, int, int, int], Event]] = []
        self._sequence = count()
        self._last = None

    def schedule(self, time: Any, phase: int, node: int, kind: str,
                 data: Mapping[str, Any] | None = None) -> Event:
        when = _nonneg(time, "time")
        if type(phase) is not int or phase not in PHASE_NAMES:
            raise ValueError("phase must be one of the defined PHASE constants")
        _validate_node(node)
        if not isinstance(kind, str) or not kind:
            raise ValueError("kind must be a nonempty string")
        if self._last is not None and (when, phase, node) < self._last:
            raise ValueError("event would precede an already processed event")
        sequence = next(self._sequence)
        event = Event(when, phase, node, kind, data, sequence)
        heappush(self._heap, ((when, phase, node, sequence), event))
        return event

    def pop(self) -> Event:
        if not self._heap:
            raise IndexError("event clock is empty")
        key, event = heappop(self._heap)
        self._last = key[:3]
        return event

    def peek(self) -> Event:
        if not self._heap:
            raise IndexError("event clock is empty")
        return self._heap[0][1]

    def __len__(self) -> int:
        return len(self._heap)

    def __bool__(self) -> bool:
        return bool(self._heap)

    def __iter__(self):
        while self._heap:
            yield self.pop()


# ---------------------------------------------------------------------------
# Ancestry and release tracking
# ---------------------------------------------------------------------------


def slot_window(slot: int) -> tuple[Decimal, Decimal]:
    """Absolute hours. Odd ordinals are the first child of a pair."""
    start = (2 * (generation(slot) - 1) + (slot + 1) % 2) * WINDOW_HOURS
    return start, start + WINDOW_HOURS


class AncestryLedger:
    """Tracks released slots 1..126, allowing at most one release per slot."""

    def __init__(self) -> None:
        self._released: dict[int, Decimal | None] = {}

    def release(self, slot: int, time: Any | None = None) -> dict[str, Any]:
        _validate_slot(slot)
        if slot in self._released:
            raise ValueError(f"slot {slot} has already been released")
        for ancestor in ancestors(slot):
            if ancestor not in self._released:
                raise ValueError(
                    f"slot {slot} requires ancestor slot {ancestor} released first")
        when = None if time is None else _nonneg(time, "release time")
        if when is not None:
            start, end = slot_window(slot)
            if not start <= when <= end:
                raise ValueError(f"slot {slot} release outside its assigned window")
        self._released[slot] = when
        return {
            "slot": slot,
            "node": node_for_slot(slot),
            "generation": generation(slot),
            "ancestors": ancestors(slot),
            "time": when,
        }

    def is_released(self, slot: int) -> bool:
        return _validate_slot(slot) in self._released

    def release_time(self, slot: int) -> Decimal | None:
        _validate_slot(slot)
        if slot not in self._released:
            raise ValueError(f"slot {slot} has not been released")
        return self._released[slot]

    def released_slots(self) -> tuple[int, ...]:
        return tuple(sorted(self._released))

    def can_release(self, slot: int) -> bool:
        _validate_slot(slot)
        if slot in self._released:
            return False
        return all(ancestor in self._released for ancestor in ancestors(slot))


# ---------------------------------------------------------------------------
# Shared workshop power ledger (25 kW default per workshop)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class PowerLoad:
    load_id: str
    workshop: str
    start_hour: Decimal
    end_hour: Decimal
    kw: Decimal
    slot: int | None = None


class PowerLedger:
    """Rejects any simultaneous workshop load exceeding the shared supply cap."""

    def __init__(self, shared_kw: Any = SHARED_SUPPLY_KW,
                 workshop_caps: Mapping[str, Any] | None = None) -> None:
        self.shared_kw = _positive(shared_kw, "shared_kw")
        self.workshop_caps = {
            name: _positive(cap, f"workshop_caps[{name}]")
            for name, cap in (workshop_caps or {}).items()
        }
        self._loads: dict[str, PowerLoad] = {}
        self._by_workshop: dict[str, list[PowerLoad]] = {}

    def capacity(self, workshop: str) -> Decimal:
        if not isinstance(workshop, str) or not workshop:
            raise ValueError("workshop must be a nonempty string")
        return self.workshop_caps.get(workshop, self.shared_kw)

    def _prepare(self, load_id: str, workshop: str, start_hour: Any,
                 end_hour: Any, kw: Any, slot: int | None) -> PowerLoad:
        if not isinstance(load_id, str) or not load_id:
            raise ValueError("load_id must be a nonempty string")
        if not isinstance(workshop, str) or not workshop:
            raise ValueError("workshop must be a nonempty string")
        start = _nonneg(start_hour, "start_hour")
        end = _nonneg(end_hour, "end_hour")
        if end <= start:
            raise ValueError("end_hour must be greater than start_hour")
        power = _positive(kw, "kw")
        if slot is not None:
            _validate_slot(slot)
        return PowerLoad(load_id, workshop, start, end, power, slot)

    def _validate(self, candidate: PowerLoad,
                  extra: Iterable[PowerLoad] = ()) -> None:
        cap = self.capacity(candidate.workshop)
        if candidate.kw > cap:
            raise ValueError(
                f"load {candidate.load_id!r} requests {candidate.kw} kW above "
                f"workshop {candidate.workshop!r} cap {cap} kW")
        existing = list(self._by_workshop.get(candidate.workshop, ()))
        existing.extend(extra)
        overlaps = [
            load for load in existing
            if load.start_hour < candidate.end_hour
            and candidate.start_hour < load.end_hour
        ]
        if not overlaps:
            return
        points = {candidate.start_hour, candidate.end_hour}
        for load in overlaps:
            points.add(max(candidate.start_hour, load.start_hour))
            points.add(min(candidate.end_hour, load.end_hour))
        ordered = sorted(points)
        for left, right in zip(ordered, ordered[1:]):
            if left >= right:
                continue
            midpoint = (left + right) / 2
            total = candidate.kw + sum(
                (load.kw for load in overlaps
                 if load.start_hour <= midpoint < load.end_hour), ZERO)
            if total > cap:
                raise ValueError(
                    f"workshop {candidate.workshop!r} power {total} kW exceeds "
                    f"shared cap {cap} kW during [{left}, {right})")

    def add_load(self, load_id: str, workshop: str, start_hour: Any,
                 end_hour: Any, kw: Any, slot: int | None = None) -> PowerLoad:
        candidate = self._prepare(load_id, workshop, start_hour, end_hour, kw, slot)
        if candidate.load_id in self._loads:
            raise ValueError(f"duplicate power load ID {load_id!r}")
        self._validate(candidate)
        self._loads[candidate.load_id] = candidate
        self._by_workshop.setdefault(candidate.workshop, []).append(candidate)
        return candidate

    def add_loads(self, loads: Iterable[Mapping[str, Any]]) -> tuple[PowerLoad, ...]:
        """Atomically validate and add several loads."""
        candidates: list[PowerLoad] = []
        seen: set[str] = set()
        for item in loads:
            candidate = self._prepare(
                item["load_id"], item["workshop"], item["start_hour"],
                item["end_hour"], item["kw"], item.get("slot"))
            if candidate.load_id in self._loads or candidate.load_id in seen:
                raise ValueError(f"duplicate power load ID {candidate.load_id!r}")
            self._validate(candidate, extra=candidates)
            candidates.append(candidate)
            seen.add(candidate.load_id)
        for candidate in candidates:
            self._loads[candidate.load_id] = candidate
            self._by_workshop.setdefault(candidate.workshop, []).append(candidate)
        return tuple(candidates)

    def load(self, load_id: str) -> PowerLoad:
        if load_id not in self._loads:
            raise KeyError(load_id)
        return self._loads[load_id]

    def active_kw(self, workshop: str, at_hour: Any) -> Decimal:
        when = _dec(at_hour, "at_hour")
        return sum((load.kw for load in self._by_workshop.get(workshop, ())
                    if load.start_hour <= when < load.end_hour), ZERO)

    def peak_kw(self, workshop: str, start_hour: Any | None = None,
                end_hour: Any | None = None) -> Decimal:
        loads = self._by_workshop.get(workshop, ())
        if not loads:
            return ZERO
        if start_hour is None:
            start = min(load.start_hour for load in loads)
        else:
            start = _nonneg(start_hour, "start_hour")
        if end_hour is None:
            end = max(load.end_hour for load in loads)
        else:
            end = _nonneg(end_hour, "end_hour")
        if end <= start:
            raise ValueError("end_hour must be greater than start_hour")
        clipped = [load for load in loads
                   if load.start_hour < end and start < load.end_hour]
        if not clipped:
            return ZERO
        points = {start, end}
        for load in clipped:
            points.add(max(start, load.start_hour))
            points.add(min(end, load.end_hour))
        ordered = sorted(points)
        peak = ZERO
        for left, right in zip(ordered, ordered[1:]):
            if left >= right:
                continue
            midpoint = (left + right) / 2
            total = sum((load.kw for load in clipped
                         if load.start_hour <= midpoint < load.end_hour), ZERO)
            peak = max(peak, total)
        return peak


# ---------------------------------------------------------------------------
# Resource ledger
# ---------------------------------------------------------------------------


@dataclass
class SlotAccount:
    slot: int
    allocation_mass: dict[str, Decimal]
    allocation_energy: Decimal
    stock: dict[str, Decimal] = field(default_factory=dict)
    energy_stock: Decimal = ZERO
    consumed_mass: dict[str, Decimal] = field(default_factory=dict)
    consumed_energy: Decimal = ZERO
    dispatch_mass: dict[str, Decimal] = field(default_factory=dict)
    dispatch_energy: Decimal = ZERO
    sent_mass: dict[str, Decimal] = field(default_factory=dict)
    sent_energy: Decimal = ZERO
    received_mass: dict[str, Decimal] = field(default_factory=dict)
    received_energy: Decimal = ZERO
    committed_mass: dict[str, Decimal] = field(default_factory=dict)
    committed_energy: Decimal = ZERO
    outbound_mass: Decimal = ZERO
    outbound_energy: Decimal = ZERO
    inbound_mass: Decimal = ZERO
    inbound_energy: Decimal = ZERO
    intervals: list[tuple[Decimal, Decimal, str]] = field(default_factory=list)
    repair_cycles: int = 0


@dataclass
class Transfer:
    transfer_id: str
    donor: int
    recipient: int
    mass: dict[str, Decimal]
    energy_kwh: Decimal
    dispatch_mass: dict[str, Decimal]
    dispatch_energy_kwh: Decimal
    loss_fraction: Decimal
    status: str = "in_transit"
    received_mass: dict[str, Decimal] = field(default_factory=dict)
    received_energy_kwh: Decimal = ZERO
    loss_mass: dict[str, Decimal] = field(default_factory=dict)
    loss_energy_kwh: Decimal = ZERO


class ResourceLedger:
    """Exact synthetic mass/energy/time ledger with transfer accounting.

    Per-slot original cumulative draw limits are 100 kg and 20,000 kWh.  A
    transfer moves compatible released stock from a donor; it cannot enlarge
    those cumulative limits or create system stock.  All quantities are
    Decimal internally; ordinary ints, floats and strings are accepted and
    converted through their decimal text.
    """

    def __init__(self, *, allocation_mass_kg: Any = SLOT_MASS_KG,
                 allocation_energy_kwh: Any = SLOT_ENERGY_KWH,
                 transfer_mass_cap_kg: Any = TRANSFER_MASS_CAP_KG,
                 transfer_energy_cap_kwh: Any = TRANSFER_ENERGY_CAP_KWH,
                 window_hours: Any = WINDOW_HOURS,
                 shared_supply_kw: Any = SHARED_SUPPLY_KW,
                 default_material: str = "standard",
                 compatible: Mapping[int, Iterable[str]] | None = None) -> None:
        self.allocation_mass_kg = _positive(allocation_mass_kg, "allocation_mass_kg")
        self.allocation_energy_kwh = _positive(allocation_energy_kwh, "allocation_energy_kwh")
        if self.allocation_mass_kg > SLOT_MASS_KG:
            raise ValueError("allocation_mass_kg cannot exceed the 100 kg slot limit")
        if self.allocation_energy_kwh > SLOT_ENERGY_KWH:
            raise ValueError("allocation_energy_kwh cannot exceed the 20000 kWh slot limit")
        self.transfer_mass_cap_kg = _nonneg(transfer_mass_cap_kg, "transfer_mass_cap_kg")
        self.transfer_energy_cap_kwh = _nonneg(transfer_energy_cap_kwh, "transfer_energy_cap_kwh")
        if self.transfer_mass_cap_kg > TRANSFER_MASS_CAP_KG:
            raise ValueError("transfer mass cap cannot exceed 30 kg")
        if self.transfer_energy_cap_kwh > TRANSFER_ENERGY_CAP_KWH:
            raise ValueError("transfer energy cap cannot exceed 6000 kWh")
        self.window_hours = _positive(window_hours, "window_hours")
        if not isinstance(default_material, str) or not default_material:
            raise ValueError("default_material must be a nonempty string")
        self.default_material = default_material
        self.accounts: dict[int, SlotAccount] = {}
        self.transfers: dict[str, Transfer] = {}
        self.transfer_order: list[str] = []
        self.power = PowerLedger(shared_supply_kw)
        self.released_stock: set[int] = set()
        self._compatible: dict[int, set[str]] = {}
        for slot, classes in (compatible or {}).items():
            self.set_compatible_materials(slot, classes)
        self._transit_mass: dict[str, Decimal] = {}
        self._transit_energy: Decimal = ZERO
        self._waste_mass: dict[str, Decimal] = {}
        self._waste_energy: Decimal = ZERO
        self._commitments: dict[str, tuple[int, dict[str, Decimal], Decimal]] = {}
        self._commit_seq = count(1)
        self._repair_seq = count(1)

    # -- slot setup and compatibility -------------------------------------

    def _ensure(self, slot: int) -> SlotAccount:
        _validate_slot(slot)
        account = self.accounts.get(slot)
        if account is None:
            account = self.register_slot(slot)
        return account

    def register_slot(self, slot: int, mass: Mapping[str, Any] | None = None,
                      energy: Any | None = None) -> SlotAccount:
        _validate_slot(slot)
        if slot in self.accounts:
            raise ValueError(f"slot {slot} is already registered")
        if mass is None:
            allocation = {self.default_material: self.allocation_mass_kg}
        else:
            allocation = _mass_map(mass)
        if _map_total(allocation) > SLOT_MASS_KG:
            raise ValueError("initial slot mass cannot exceed 100 kg")
        initial_energy = (self.allocation_energy_kwh if energy is None
                          else _nonneg(energy, "energy"))
        if initial_energy > SLOT_ENERGY_KWH:
            raise ValueError("initial slot energy cannot exceed 20000 kWh")
        account = SlotAccount(
            slot=slot,
            allocation_mass=dict(allocation),
            allocation_energy=initial_energy,
            stock=dict(allocation),
            energy_stock=initial_energy,
        )
        self.accounts[slot] = account
        return account

    def set_compatible_materials(self, slot: int,
                                 classes: Iterable[str] | str) -> None:
        _validate_slot(slot)
        if isinstance(classes, str):
            classes = (classes,)
        cleaned = {name for name in classes
                   if isinstance(name, str) and name}
        if not cleaned:
            raise ValueError("supply at least one compatible material class")
        self._compatible[slot] = cleaned

    def release_stock(self, slot: int) -> None:
        """Make a closed/released donor's residual stock available to transfer."""
        _validate_slot(slot)
        self._ensure(slot)
        self.released_stock.add(slot)

    # -- balances and totals ----------------------------------------------

    def balance(self, slot: int) -> dict[str, Any]:
        account = self._ensure(slot)
        time_used = sum((end - start for start, end, _ in account.intervals), ZERO)
        return {
            "slot": slot,
            "mass": dict(account.stock),
            "energy_kwh": account.energy_stock,
            "consumed_mass": dict(account.consumed_mass),
            "consumed_energy_kwh": account.consumed_energy,
            "committed_mass": dict(account.committed_mass),
            "committed_energy_kwh": account.committed_energy,
            "outbound_mass_kg": account.outbound_mass,
            "outbound_energy_kwh": account.outbound_energy,
            "inbound_mass_kg": account.inbound_mass,
            "inbound_energy_kwh": account.inbound_energy,
            "time_used_hours": time_used,
            "repair_cycles": account.repair_cycles,
        }

    def totals(self) -> dict[str, Any]:
        def summed(attr: str) -> dict[str, Decimal]:
            result: dict[str, Decimal] = {}
            for account in self.accounts.values():
                _add_map(result, getattr(account, attr))
            return result

        stock_mass = summed("stock")
        stock_energy = sum((a.energy_stock for a in self.accounts.values()), ZERO)
        consumed_mass = summed("consumed_mass")
        consumed_energy = sum((a.consumed_energy for a in self.accounts.values()), ZERO)
        dispatch_mass = summed("dispatch_mass")
        dispatch_energy = sum((a.dispatch_energy for a in self.accounts.values()), ZERO)
        allocated_mass = summed("allocation_mass")
        allocated_energy = sum((a.allocation_energy for a in self.accounts.values()), ZERO)
        return {
            "allocated_mass": allocated_mass,
            "allocated_energy_kwh": allocated_energy,
            "stock_mass": stock_mass,
            "stock_energy_kwh": stock_energy,
            "consumed_mass": consumed_mass,
            "consumed_energy_kwh": consumed_energy,
            "dispatched_mass": dispatch_mass,
            "dispatched_energy_kwh": dispatch_energy,
            "in_transit_mass": dict(self._transit_mass),
            "in_transit_energy_kwh": self._transit_energy,
            "waste_mass": dict(self._waste_mass),
            "waste_energy_kwh": self._waste_energy,
        }

    # -- availability helpers ---------------------------------------------

    def _free_mass(self, account: SlotAccount, material: str) -> Decimal:
        return (account.stock.get(material, ZERO)
                - account.committed_mass.get(material, ZERO))

    def _free_energy(self, account: SlotAccount) -> Decimal:
        return account.energy_stock - account.committed_energy

    def _check_available(self, account: SlotAccount,
                         mass: Mapping[str, Decimal], energy: Decimal) -> None:
        for material, kg in mass.items():
            if self._free_mass(account, material) < kg:
                raise ValueError(
                    f"slot {account.slot} has insufficient free {material!r} "
                    f"mass ({self._free_mass(account, material)} < {kg} kg)")
        if self._free_energy(account) < energy:
            raise ValueError(
                f"slot {account.slot} has insufficient free energy "
                f"({self._free_energy(account)} < {energy} kWh)")

    def _check_cumulative(self, account: SlotAccount,
                          mass: Mapping[str, Decimal], energy: Decimal) -> None:
        if _map_total(account.consumed_mass) + _map_total(mass) > SLOT_MASS_KG:
            raise ValueError(
                f"slot {account.slot} cumulative mass would exceed the 100 kg limit")
        if account.consumed_energy + energy > SLOT_ENERGY_KWH:
            raise ValueError(
                f"slot {account.slot} cumulative energy would exceed the 20000 kWh limit")

    # -- consumption, commitments and time --------------------------------

    def consume(self, slot: int, mass: Mapping[str, Any] | None = None,
                energy: Any = ZERO, *, label: str | None = None) -> dict[str, Any]:
        account = self._ensure(slot)
        mass_map = _mass_map(mass)
        energy_value = _nonneg(energy, "energy")
        self._check_available(account, mass_map, energy_value)
        self._check_cumulative(account, mass_map, energy_value)
        _sub_map(account.stock, mass_map)
        _add_map(account.consumed_mass, mass_map)
        account.energy_stock -= energy_value
        account.consumed_energy += energy_value
        return {
            "slot": slot,
            "mass": dict(mass_map),
            "energy_kwh": energy_value,
            "label": label,
        }

    def commit(self, slot: int, mass: Mapping[str, Any] | None = None,
               energy: Any = ZERO) -> str:
        """Reserve donor stock for an outstanding obligation."""
        account = self._ensure(slot)
        mass_map = _mass_map(mass)
        energy_value = _nonneg(energy, "energy")
        self._check_available(account, mass_map, energy_value)
        token = f"commit-{next(self._commit_seq)}"
        self._commitments[token] = (slot, dict(mass_map), energy_value)
        _add_map(account.committed_mass, mass_map)
        account.committed_energy += energy_value
        return token

    def release_commitment(self, token: str) -> None:
        if token not in self._commitments:
            raise KeyError(token)
        slot, mass_map, energy_value = self._commitments.pop(token)
        account = self._ensure(slot)
        _sub_map(account.committed_mass, mass_map)
        account.committed_energy -= energy_value

    def _check_time(self, account: SlotAccount, start: Decimal,
                    end: Decimal, label: str) -> None:
        if start < ZERO:
            raise ValueError("action start must be non-negative")
        if end <= start:
            raise ValueError("action end must be after its start")
        if end > self.window_hours:
            raise ValueError(
                f"action [{start}, {end}) ends after the {self.window_hours} h deadline")
        for existing_start, existing_end, existing_label in account.intervals:
            if start < existing_end and existing_start < end:
                raise ValueError(
                    f"action [{start}, {end}) overlaps {existing_label!r} "
                    f"[{existing_start}, {existing_end}) in slot {account.slot}")

    def record_time(self, slot: int, start_hour: Any, end_hour: Any,
                    *, label: str = "action") -> dict[str, Any]:
        account = self._ensure(slot)
        start = _nonneg(start_hour, "start_hour")
        end = _nonneg(end_hour, "end_hour")
        self._check_time(account, start, end, label)
        account.intervals.append((start, end, label))
        return {"slot": slot, "start_hour": start, "end_hour": end, "label": label}

    def record_build(self, slot: int, design: str, *, start_hour: Any = ZERO,
                     material: str | None = None, workshop: str = "shared",
                     label: str | None = None) -> dict[str, Any]:
        if design not in HARDWARE:
            raise ValueError("design must be one of A, B or C")
        account = self._ensure(slot)
        start = _nonneg(start_hour, "start_hour")
        end = start + NOMINAL_BUILD_HOURS
        action_label = label or f"build:{design}"
        self._check_time(account, start, end, action_label)
        chosen_material = material or self.default_material
        if not isinstance(chosen_material, str) or not chosen_material:
            raise ValueError("material must be a nonempty string")
        budget = hardware_budget(design)
        mass_map = {chosen_material: budget["build_mass_kg"]}
        energy_value = budget["build_energy_kwh"]
        self._check_available(account, mass_map, energy_value)
        self._check_cumulative(account, mass_map, energy_value)
        # Same uniform nominal load used by the replacement policy.
        # Validate before mutating stock so a refused build costs nothing.
        self.power.add_load(f"build:{slot}@{start}", workshop, start, end,
                            energy_value / NOMINAL_BUILD_HOURS, slot)
        _sub_map(account.stock, mass_map)
        _add_map(account.consumed_mass, mass_map)
        account.energy_stock -= energy_value
        account.consumed_energy += energy_value
        account.intervals.append((start, end, action_label))
        return {
            "slot": slot,
            "design": design,
            "start_hour": start,
            "end_hour": end,
            "mass": dict(mass_map),
            "energy_kwh": energy_value,
        }

    def schedule_repair(self, slot: int, start_hour: Any, *,
                        workshop: str = "shared",
                        mass: Mapping[str, Any] | None = None) -> dict[str, Any]:
        """Schedule one nominal 215 kWh, 16.4 h repair cycle in a slot.

        The repair stages run at the shared supply cap: the 160 kWh stage
        occupies the full 25 kW for 6.4 h.  All stage checks are atomic.
        """
        account = self._ensure(slot)
        start = _nonneg(start_hour, "start_hour")
        end = start + REPAIR_HOURS
        action_label = f"repair:slot{slot}@{start}"
        self._check_time(account, start, end, action_label)
        mass_map = _mass_map(mass)
        self._check_available(account, mass_map, REPAIR_KWH)
        self._check_cumulative(account, mass_map, REPAIR_KWH)
        sequence = next(self._repair_seq)
        offset = ZERO
        loads = []
        stages = []
        for index, (kwh, duration, kw) in enumerate(REPAIR_STAGES):
            stage_start = start + offset
            stage_end = stage_start + duration
            loads.append({
                "load_id": f"repair:{sequence}:slot{slot}:stage{index}",
                "workshop": workshop,
                "start_hour": stage_start,
                "end_hour": stage_end,
                "kw": kw,
                "slot": slot,
            })
            stages.append({
                "index": index,
                "energy_kwh": kwh,
                "duration_hours": duration,
                "kw": kw,
                "start_hour": stage_start,
                "end_hour": stage_end,
            })
            offset += duration
        if offset != REPAIR_HOURS:
            raise ValueError("repair stage durations disagree with the cycle time")
        added = self.power.add_loads(loads)
        _sub_map(account.stock, mass_map)
        _add_map(account.consumed_mass, mass_map)
        account.energy_stock -= REPAIR_KWH
        account.consumed_energy += REPAIR_KWH
        account.intervals.append((start, end, action_label))
        account.repair_cycles += 1
        return {
            "slot": slot,
            "start_hour": start,
            "end_hour": end,
            "energy_kwh": REPAIR_KWH,
            "mass": dict(mass_map),
            "workshop": workshop,
            "stages": stages,
            "load_ids": [load.load_id for load in added],
            "repair_cycle": account.repair_cycles,
        }

    # -- transfers ---------------------------------------------------------

    def create_transfer(self, transfer_id: str, donor: int, recipient: int,
                        *, mass: Mapping[str, Any] | None = None,
                        energy: Any = ZERO, loss_fraction: Any = ZERO,
                        dispatch_mass: Mapping[str, Any] | None = None,
                        dispatch_energy: Any = ZERO) -> Transfer:
        """Create a transfer; stock remains in transit until ``deliver``.

        Every transfer ID may be used once.  The donor's stock must have been
        released, be compatible with the recipient, be uncommitted and within
        both the 30 kg / 6000 kWh lifetime outbound and inbound caps.  Dispatch
        cost is charged to the donor only when separately affordable.
        """
        if not isinstance(transfer_id, str) or not transfer_id:
            raise ValueError("transfer_id must be a nonempty string")
        if transfer_id in self.transfers:
            raise ValueError(f"duplicate transfer ID {transfer_id!r}")
        _validate_slot(donor, "donor")
        _validate_slot(recipient, "recipient")
        if donor == recipient:
            raise ValueError("donor and recipient must be different slots")
        if parent_slot(donor) != parent_slot(recipient):
            raise ValueError("transfers require siblings")
        if generation(recipient) == 2 and donor > recipient:
            raise ValueError("future G2 donor")
        donor_account = self._ensure(donor)
        recipient_account = self._ensure(recipient)
        if donor not in self.released_stock:
            raise ValueError(
                f"future donor: stock for slot {donor} has not been released")
        sent_mass = _mass_map(mass)
        sent_energy = _nonneg(energy, "energy")
        sent_total_mass = _map_total(sent_mass)
        if sent_total_mass == ZERO and sent_energy == ZERO:
            raise ValueError("transfer must move positive mass or energy")
        loss = _nonneg(loss_fraction, "loss_fraction")
        if loss > D("1"):
            raise ValueError("loss_fraction must be in [0, 1]")
        dispatch_map = _mass_map(dispatch_mass)
        dispatch_value = _nonneg(dispatch_energy, "dispatch_energy")
        allowed = self._compatible.get(recipient)
        if allowed is not None:
            incompatible = sorted(set(sent_mass) - allowed)
            if incompatible:
                raise ValueError(
                    f"incompatible material(s) for recipient {recipient}: "
                    f"{', '.join(incompatible)}")
        if donor_account.outbound_mass + sent_total_mass > self.transfer_mass_cap_kg:
            raise ValueError("transfer exceeds donor lifetime outbound mass cap")
        if donor_account.outbound_energy + sent_energy > self.transfer_energy_cap_kwh:
            raise ValueError("transfer exceeds donor lifetime outbound energy cap")
        if recipient_account.inbound_mass + sent_total_mass > self.transfer_mass_cap_kg:
            raise ValueError("transfer exceeds recipient lifetime inbound mass cap")
        if recipient_account.inbound_energy + sent_energy > self.transfer_energy_cap_kwh:
            raise ValueError("transfer exceeds recipient lifetime inbound energy cap")
        required_mass = dict(sent_mass)
        _add_map(required_mass, dispatch_map)
        self._check_available(donor_account, required_mass,
                              sent_energy + dispatch_value)
        # Deduct donor stock and record transit at creation time.
        _sub_map(donor_account.stock, required_mass)
        donor_account.energy_stock -= sent_energy + dispatch_value
        _add_map(donor_account.sent_mass, sent_mass)
        donor_account.sent_energy += sent_energy
        _add_map(donor_account.dispatch_mass, dispatch_map)
        donor_account.dispatch_energy += dispatch_value
        donor_account.outbound_mass += sent_total_mass
        donor_account.outbound_energy += sent_energy
        recipient_account.inbound_mass += sent_total_mass
        recipient_account.inbound_energy += sent_energy
        _add_map(self._transit_mass, sent_mass)
        self._transit_energy += sent_energy
        transfer = Transfer(
            transfer_id=transfer_id,
            donor=donor,
            recipient=recipient,
            mass=dict(sent_mass),
            energy_kwh=sent_energy,
            dispatch_mass=dict(dispatch_map),
            dispatch_energy_kwh=dispatch_value,
            loss_fraction=loss,
        )
        self.transfers[transfer_id] = transfer
        self.transfer_order.append(transfer_id)
        return transfer

    def deliver(self, transfer_id: str) -> Transfer:
        if transfer_id not in self.transfers:
            raise KeyError(transfer_id)
        transfer = self.transfers[transfer_id]
        if transfer.status != "in_transit":
            raise ValueError(f"transfer {transfer_id!r} has already been delivered")
        recipient = self._ensure(transfer.recipient)
        for material, sent in transfer.mass.items():
            loss = sent * transfer.loss_fraction
            received = sent - loss
            _add_to_map(recipient.stock, material, received)
            _add_to_map(recipient.received_mass, material, received)
            _add_to_map(transfer.received_mass, material, received)
            if loss > ZERO:
                _add_to_map(transfer.loss_mass, material, loss)
                _add_to_map(self._waste_mass, material, loss)
            self._transit_mass[material] = self._transit_mass.get(material, ZERO) - sent
            if self._transit_mass[material] == ZERO:
                self._transit_mass.pop(material, None)
        loss_energy = transfer.energy_kwh * transfer.loss_fraction
        received_energy = transfer.energy_kwh - loss_energy
        recipient.energy_stock += received_energy
        recipient.received_energy += received_energy
        transfer.received_energy_kwh = received_energy
        transfer.loss_energy_kwh = loss_energy
        self._transit_energy -= transfer.energy_kwh
        if self._transit_energy == ZERO:
            self._transit_energy = ZERO
        if loss_energy > ZERO:
            self._waste_energy += loss_energy
        transfer.status = "delivered"
        return transfer

    # -- release and reconciliation ---------------------------------------

    def release_decision(self, slot: int, *, verified: bool = False,
                         reference_ok: bool = False,
                         checks_complete: bool = False) -> dict[str, Any]:
        """Evaluate release prerequisites; energy allowance alone is insufficient."""
        self._ensure(slot)
        reasons = []
        if not verified:
            reasons.append("verification not complete")
        if not reference_ok:
            reasons.append("independent reference missing")
        if not checks_complete:
            reasons.append("required checks incomplete")
        return {"slot": slot, "allowed": not reasons, "reasons": reasons}

    def reconcile(self) -> dict[str, Any]:
        """Assert non-negativity and exact mass/energy conservation."""
        tolerance = D("1e-12")
        classes: set[str] = set(self._transit_mass) | set(self._waste_mass)
        for account in self.accounts.values():
            classes.update(account.allocation_mass, account.stock,
                           account.consumed_mass, account.dispatch_mass,
                           account.sent_mass, account.received_mass,
                           account.committed_mass)
        for material in sorted(classes):
            allocated = sum((a.allocation_mass.get(material, ZERO)
                             for a in self.accounts.values()), ZERO)
            stock = sum((a.stock.get(material, ZERO)
                         for a in self.accounts.values()), ZERO)
            consumed = sum((a.consumed_mass.get(material, ZERO)
                            for a in self.accounts.values()), ZERO)
            dispatched = sum((a.dispatch_mass.get(material, ZERO)
                              for a in self.accounts.values()), ZERO)
            waste = self._waste_mass.get(material, ZERO)
            transit = self._transit_mass.get(material, ZERO)
            for label, value in (("stock", stock), ("consumed", consumed),
                                 ("dispatched", dispatched), ("waste", waste),
                                 ("transit", transit)):
                if value < ZERO:
                    raise ValueError(f"negative {material} {label}: {value}")
            if abs(allocated - (stock + consumed + dispatched + waste + transit)) > tolerance:
                raise ValueError(
                    f"mass conservation failed for {material!r}: "
                    f"allocated {allocated}, accounted "
                    f"{stock + consumed + dispatched + waste + transit}")
            for account in self.accounts.values():
                for label, value in (
                    ("stock", account.stock.get(material, ZERO)),
                    ("consumed", account.consumed_mass.get(material, ZERO)),
                    ("dispatch", account.dispatch_mass.get(material, ZERO)),
                    ("sent", account.sent_mass.get(material, ZERO)),
                    ("received", account.received_mass.get(material, ZERO)),
                    ("committed", account.committed_mass.get(material, ZERO)),
                ):
                    if value < ZERO:
                        raise ValueError(
                            f"slot {account.slot} negative {material} {label}: {value}")
                lhs = (account.allocation_mass.get(material, ZERO)
                       + account.received_mass.get(material, ZERO))
                rhs = (account.stock.get(material, ZERO)
                       + account.consumed_mass.get(material, ZERO)
                       + account.dispatch_mass.get(material, ZERO)
                       + account.sent_mass.get(material, ZERO))
                if abs(lhs - rhs) > tolerance:
                    raise ValueError(
                        f"slot {account.slot} {material!r} conservation failed: "
                        f"{lhs} != {rhs}")
                if (account.stock.get(material, ZERO)
                        < account.committed_mass.get(material, ZERO) - tolerance):
                    raise ValueError(
                        f"slot {account.slot} committed {material!r} exceeds stock")
        allocated_energy = sum((a.allocation_energy for a in self.accounts.values()), ZERO)
        stock_energy = sum((a.energy_stock for a in self.accounts.values()), ZERO)
        consumed_energy = sum((a.consumed_energy for a in self.accounts.values()), ZERO)
        dispatch_energy = sum((a.dispatch_energy for a in self.accounts.values()), ZERO)
        accounted_energy = (stock_energy + consumed_energy + dispatch_energy
                            + self._waste_energy + self._transit_energy)
        for label, value in (("stock", stock_energy), ("consumed", consumed_energy),
                             ("dispatched", dispatch_energy),
                             ("waste", self._waste_energy),
                             ("transit", self._transit_energy)):
            if value < ZERO:
                raise ValueError(f"negative energy {label}: {value}")
        if abs(allocated_energy - accounted_energy) > tolerance:
            raise ValueError(
                f"energy conservation failed: allocated {allocated_energy}, "
                f"accounted {accounted_energy}")
        for account in self.accounts.values():
            if (account.energy_stock < ZERO or account.consumed_energy < ZERO
                    or account.dispatch_energy < ZERO or account.sent_energy < ZERO
                    or account.received_energy < ZERO or account.committed_energy < ZERO):
                raise ValueError(f"slot {account.slot} has a negative energy term")
            lhs = account.allocation_energy + account.received_energy
            rhs = (account.energy_stock + account.consumed_energy
                   + account.dispatch_energy + account.sent_energy)
            if abs(lhs - rhs) > tolerance:
                raise ValueError(
                    f"slot {account.slot} energy conservation failed: {lhs} != {rhs}")
            if account.energy_stock < account.committed_energy - tolerance:
                raise ValueError(f"slot {account.slot} committed energy exceeds stock")
        # Transit totals must match the active transfers exactly.
        expected_transit_mass: dict[str, Decimal] = {}
        expected_transit_energy = ZERO
        for transfer in self.transfers.values():
            if transfer.status == "in_transit":
                _add_map(expected_transit_mass, transfer.mass)
                expected_transit_energy += transfer.energy_kwh
        for material in set(expected_transit_mass) | set(self._transit_mass):
            if abs(expected_transit_mass.get(material, ZERO)
                   - self._transit_mass.get(material, ZERO)) > tolerance:
                raise ValueError("in-transit mass does not match active transfers")
        if abs(expected_transit_energy - self._transit_energy) > tolerance:
            raise ValueError("in-transit energy does not match active transfers")
        return self.totals()
