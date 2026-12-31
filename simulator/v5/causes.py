"""V5.2 synthetic common-cause, outage and shared-reference fixtures.

Every probability, seed, batch, depot, workshop, reference, verifier, attempt
and vote model in this module is a clearly labelled synthetic input.  The
fixtures exercise dependence, shared-scope outages and verification error
accounting; they are not calibrated measurements and support no physical
reliability or confirmatory claim.

Only the Python standard library is used.
"""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from random import Random
from typing import Any, Iterable, Sequence

GENERATIONS = 6
OUTAGE_MARGINALS = (0.0, 0.005, 0.006)
OUTAGE_MODELS = ("independent_generations", "one_mission_draw")

SHARED_CAUSES = (
    "batch",
    "depot",
    "power",
    "reference",
    "verifier",
    "depot_and_power",
)

ASSESSMENT_GROUP_SIZES = (5, 5)
CHECK_GROUP_SIZE = 5
REFERENCE_MODES = ("independent", "shared_bad")

OUTCOME_KEYS = (
    "false_accept",
    "false_reject",
    "missed_opportunity",
    "withheld_defective",
    "true_accept",
    "true_reject",
)


def _probability(value: Any, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a real number in [0, 1]")
    result = float(value)
    if not 0.0 <= result <= 1.0:
        raise ValueError(f"{name} must lie in [0, 1]")
    return result


def _trials(value: Any, name: str = "trials") -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"{name} must be a positive integer")
    return value


def _seed(value: Any, name: str = "seed") -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} must be an integer")
    return value


def derive_seed(seed: int, *labels: Any) -> int:
    """Derive an independent deterministic 64-bit seed from named labels."""
    seed = _seed(seed)
    digest = sha256(str(seed).encode("utf-8"))
    for label in labels:
        digest.update(b"\x00")
        digest.update(str(label).encode("utf-8"))
    return int.from_bytes(digest.digest()[:8], "big")


# ---------------------------------------------------------------------------
# Generation outage models
# ---------------------------------------------------------------------------


def analytic_survival(outage_probability: float, model: str) -> float:
    """Analytic mission survival for an outage marginal.

    Independent per-generation draws survive with ``(1 - c)^6``.  The
    one-mission catastrophic draw repeats a single Bernoulli state in all
    six generations, so mission survival is ``1 - c``.
    """
    c = _probability(outage_probability, "outage_probability")
    if model not in OUTAGE_MODELS:
        raise ValueError(f"model must be one of {OUTAGE_MODELS}")
    if model == "independent_generations":
        return (1.0 - c) ** GENERATIONS
    return 1.0 - c


def _draw_outage_mission(rng: Random, c: float, model: str) -> bool:
    if model == "one_mission_draw":
        return rng.random() >= c
    for _ in range(GENERATIONS):
        if rng.random() < c:
            return False
    return True


def simulate_outage_survival(
    outage_probability: float,
    model: str,
    trials: int,
    seed: int,
) -> dict[str, Any]:
    """Simulate synthetic mission survival under one outage model."""
    c = _probability(outage_probability, "outage_probability")
    if model not in OUTAGE_MODELS:
        raise ValueError(f"model must be one of {OUTAGE_MODELS}")
    trials = _trials(trials)
    seed = _seed(seed)
    rng = Random(derive_seed(seed, "outage", model, repr(c)))
    survivals = sum(
        1 for _ in range(trials) if _draw_outage_mission(rng, c, model)
    )
    estimate = survivals / trials
    analytic = analytic_survival(c, model)
    return {
        "synthetic": True,
        "model": model,
        "marginal": c,
        "trials": trials,
        "survivals": survivals,
        "estimate": estimate,
        "analytic": analytic,
        "absolute_error": abs(estimate - analytic),
    }


def compare_outage_models(
    outage_probability: float,
    trials: int,
    seed: int,
) -> dict[str, Any]:
    """Compare both outage models at one per-generation marginal."""
    c = _probability(outage_probability, "outage_probability")
    trials = _trials(trials)
    seed = _seed(seed)
    independent = simulate_outage_survival(
        c, "independent_generations", trials, seed
    )
    one_mission = simulate_outage_survival(
        c, "one_mission_draw", trials, seed
    )
    return {
        "synthetic": True,
        "marginal": c,
        "trials": trials,
        "independent_generations": independent,
        "one_mission_draw": one_mission,
        "analytic_gap": (
            one_mission["analytic"] - independent["analytic"]
        ),
        "estimate_gap": (
            one_mission["estimate"] - independent["estimate"]
        ),
    }


def outage_comparison_table(
    trials: int,
    seed: int,
) -> tuple[dict[str, Any], ...]:
    """Return one comparison record per study outage marginal."""
    trials = _trials(trials)
    seed = _seed(seed)
    return tuple(
        compare_outage_models(c, trials, seed) for c in OUTAGE_MARGINALS
    )


# ---------------------------------------------------------------------------
# Forced shared-scope causes
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class SyntheticAttempt:
    """A synthetic attempt with its declared shared dependencies."""

    attempt_id: str
    batch: str
    uses_depot: bool
    uses_power: bool
    reference: str
    verifier: str
    ground_truth_good: bool = True


def synthetic_attempts(
    seed: int,
    count: int = 12,
) -> tuple[SyntheticAttempt, ...]:
    """Generate deterministic synthetic attempts sharing declared scopes."""
    seed = _seed(seed)
    if isinstance(count, bool) or not isinstance(count, int) or count <= 0:
        raise ValueError("count must be a positive integer")
    rng = Random(derive_seed(seed, "synthetic-attempts"))
    batches = ("synthetic-batch-1", "synthetic-batch-2", "synthetic-batch-3")
    references = ("synthetic-reference-1", "synthetic-reference-2")
    verifiers = ("synthetic-verifier-1", "synthetic-verifier-2")
    attempts = []
    for index in range(count):
        attempts.append(
            SyntheticAttempt(
                attempt_id=f"synthetic-attempt-{index + 1:03d}",
                batch=batches[index % len(batches)],
                uses_depot=rng.random() < 0.6,
                uses_power=rng.random() < 0.6,
                reference=references[index % len(references)],
                verifier=verifiers[index % len(verifiers)],
                ground_truth_good=rng.random() < 0.8,
            )
        )
    return tuple(attempts)


def _validate_attempts(
    attempts: Iterable[SyntheticAttempt],
) -> tuple[SyntheticAttempt, ...]:
    items = tuple(attempts)
    if not items:
        raise ValueError("at least one synthetic attempt is required")
    for item in items:
        if not isinstance(item, SyntheticAttempt):
            raise TypeError("attempts must contain SyntheticAttempt values")
    return items


def force_shared_cause(
    cause: str,
    attempts: Iterable[SyntheticAttempt],
    *,
    target: str | None = None,
) -> dict[str, Any]:
    """Force one declared shared cause to its full scope.

    ``batch``, ``reference`` and ``verifier`` target a named shared scope
    (defaulting to the first attempt's value).  ``depot`` and ``power``
    affect every attempt using that dependency.  ``depot_and_power`` is the
    joint outage affecting every attempt that uses either dependency.
    """
    if cause not in SHARED_CAUSES:
        raise ValueError(f"cause must be one of {SHARED_CAUSES}")
    items = _validate_attempts(attempts)

    if cause in ("batch", "reference", "verifier"):
        attribute = {
            "batch": "batch",
            "reference": "reference",
            "verifier": "verifier",
        }[cause]
        resolved = target if target is not None else getattr(items[0], attribute)
        if not isinstance(resolved, str) or not resolved:
            raise ValueError("target must be a nonempty string")
        known = {getattr(item, attribute) for item in items}
        if resolved not in known:
            raise ValueError(
                f"target {resolved!r} is not present in the attempt fixture"
            )
        affected = [item for item in items if getattr(item, attribute) == resolved]
    else:
        if target is not None:
            raise ValueError(
                "target is only valid for batch, reference or verifier causes"
            )
        resolved = None
        if cause == "depot":
            affected = [item for item in items if item.uses_depot]
        elif cause == "power":
            affected = [item for item in items if item.uses_power]
        else:  # depot_and_power
            affected = [
                item for item in items
                if item.uses_depot or item.uses_power
            ]

    affected_ids = {item.attempt_id for item in affected}
    unaffected = [item for item in items if item.attempt_id not in affected_ids]
    return {
        "synthetic": True,
        "cause": cause,
        "forced": True,
        "target": resolved,
        "affected_attempt_ids": tuple(item.attempt_id for item in affected),
        "unaffected_attempt_ids": tuple(item.attempt_id for item in unaffected),
        "affected_count": len(affected),
        "unaffected_count": len(unaffected),
        "depot_affected": sum(1 for item in affected if item.uses_depot),
        "power_affected": sum(1 for item in affected if item.uses_power),
        "both_depot_and_power": sum(
            1 for item in affected if item.uses_depot and item.uses_power
        ),
    }


def force_all_shared_causes(
    attempts: Iterable[SyntheticAttempt],
) -> dict[str, dict[str, Any]]:
    """Force each of the six study shared causes on the same fixture."""
    items = _validate_attempts(attempts)
    return {
        cause: force_shared_cause(cause, items) for cause in SHARED_CAUSES
    }


def simulate_shared_cause_draws(
    cause: str,
    attempts: Iterable[SyntheticAttempt],
    active_probability: float,
    trials: int,
    seed: int,
    *,
    target: str | None = None,
) -> dict[str, Any]:
    """Draw one shared-cause state per synthetic mission at its full scope."""
    probability = _probability(active_probability, "active_probability")
    trials = _trials(trials)
    seed = _seed(seed)
    effect = force_shared_cause(cause, attempts, target=target)
    affected_per_mission = effect["affected_count"]
    rng = Random(
        derive_seed(
            seed,
            "shared-cause",
            cause,
            "" if effect["target"] is None else effect["target"],
            repr(probability),
        )
    )
    active_missions = 0
    outage_attempts = 0
    for _ in range(trials):
        if rng.random() < probability:
            active_missions += 1
            outage_attempts += affected_per_mission
    return {
        "synthetic": True,
        "cause": cause,
        "target": effect["target"],
        "active_probability": probability,
        "trials": trials,
        "active_missions": active_missions,
        "affected_attempts_per_active_mission": affected_per_mission,
        "outage_attempts": outage_attempts,
        "mean_outages_per_mission": outage_attempts / trials,
    }


# ---------------------------------------------------------------------------
# Two five-member verification checks and shared bad references
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class VerificationParameters:
    """Synthetic per-member vote and shared-reference probabilities."""

    good_accept: float = 0.99
    defect_accept: float = 0.02
    bad_reference_good_accept: float = 0.30
    bad_reference_defect_accept: float = 0.95
    reference_bad_probability: float = 0.10

    def __post_init__(self) -> None:
        for name in (
            "good_accept",
            "defect_accept",
            "bad_reference_good_accept",
            "bad_reference_defect_accept",
            "reference_bad_probability",
        ):
            _probability(getattr(self, name), name)


@dataclass(frozen=True)
class AssessmentRecord:
    """One synthetic candidate assessment by two five-member checks."""

    synthetic: bool
    ground_truth_good: bool
    available: bool
    reference_mode: str
    reference_bad_flags: tuple[bool, ...]
    votes: tuple[tuple[bool, ...], tuple[bool, ...]]
    check_accepts: tuple[bool, bool]
    dual_accept: bool

    @property
    def single_accept(self) -> bool:
        return self.check_accepts[0]


def majority_accept(votes: Sequence[bool], size: int = CHECK_GROUP_SIZE) -> bool:
    """Majority rule for a fixed-size five-member check."""
    if len(votes) != size:
        raise ValueError(f"a check must contain exactly {size} votes")
    return sum(1 for vote in votes if vote) > size // 2


def classify_outcome(
    *,
    ground_truth_good: bool,
    accepted: bool,
    available: bool = True,
) -> dict[str, bool]:
    """Classify false accept, false reject and missed opportunity separately.

    An unavailable good candidate is a missed opportunity, not a false
    reject.  An unavailable defective candidate is a withheld defect; it is
    neither a false accept nor a false reject.
    """
    if not isinstance(ground_truth_good, bool) or not isinstance(accepted, bool):
        raise TypeError("ground_truth_good and accepted must be booleans")
    if not isinstance(available, bool):
        raise TypeError("available must be a boolean")
    outcome = {key: False for key in OUTCOME_KEYS}
    if not available:
        if ground_truth_good:
            outcome["missed_opportunity"] = True
        else:
            outcome["withheld_defective"] = True
        return outcome
    if ground_truth_good:
        if accepted:
            outcome["true_accept"] = True
        else:
            outcome["false_reject"] = True
    else:
        if accepted:
            outcome["false_accept"] = True
        else:
            outcome["true_reject"] = True
    return outcome


def assess_candidate(
    *,
    ground_truth_good: bool,
    reference_mode: str,
    rng: Random,
    parameters: VerificationParameters | None = None,
    forced_reference_bad: bool | None = None,
    available: bool = True,
) -> AssessmentRecord:
    """Assess one synthetic candidate with two five-member checks.

    In ``independent`` mode each of the ten members draws its own reference
    state.  In ``shared_bad`` mode one reference state is shared by all ten
    members of both checks.  ``forced_reference_bad`` overrides the draw.
    """
    if not isinstance(ground_truth_good, bool):
        raise TypeError("ground_truth_good must be a boolean")
    if not isinstance(available, bool):
        raise TypeError("available must be a boolean")
    if reference_mode not in REFERENCE_MODES:
        raise ValueError(f"reference_mode must be one of {REFERENCE_MODES}")
    if forced_reference_bad is not None and not isinstance(
        forced_reference_bad, bool
    ):
        raise TypeError("forced_reference_bad must be a boolean or None")
    params = parameters if parameters is not None else VerificationParameters()
    if not isinstance(params, VerificationParameters):
        raise TypeError("parameters must be a VerificationParameters value")
    if not hasattr(rng, "random"):
        raise TypeError("rng must provide a random() method")

    members = sum(ASSESSMENT_GROUP_SIZES)
    if not available:
        return AssessmentRecord(
            synthetic=True,
            ground_truth_good=ground_truth_good,
            available=False,
            reference_mode=reference_mode,
            reference_bad_flags=(),
            votes=((), ()),
            check_accepts=(False, False),
            dual_accept=False,
        )

    if forced_reference_bad is not None:
        flags = (forced_reference_bad,) * members
    elif reference_mode == "shared_bad":
        shared = rng.random() < params.reference_bad_probability
        flags = (shared,) * members
    else:
        flags = tuple(
            rng.random() < params.reference_bad_probability
            for _ in range(members)
        )

    votes_all: list[bool] = []
    for bad_reference in flags:
        if ground_truth_good:
            accept_probability = (
                params.bad_reference_good_accept
                if bad_reference
                else params.good_accept
            )
        else:
            accept_probability = (
                params.bad_reference_defect_accept
                if bad_reference
                else params.defect_accept
            )
        votes_all.append(rng.random() < accept_probability)

    groups = []
    offset = 0
    for size in ASSESSMENT_GROUP_SIZES:
        groups.append(tuple(votes_all[offset:offset + size]))
        offset += size
    votes = (groups[0], groups[1])
    check_accepts = (
        majority_accept(votes[0], ASSESSMENT_GROUP_SIZES[0]),
        majority_accept(votes[1], ASSESSMENT_GROUP_SIZES[1]),
    )
    return AssessmentRecord(
        synthetic=True,
        ground_truth_good=ground_truth_good,
        available=True,
        reference_mode=reference_mode,
        reference_bad_flags=flags,
        votes=votes,
        check_accepts=check_accepts,
        dual_accept=check_accepts[0] and check_accepts[1],
    )


def _empty_metrics() -> dict[str, int]:
    return {key: 0 for key in OUTCOME_KEYS}


def simulate_verification_cohort(
    trials: int,
    seed: int,
    reference_mode: str,
    *,
    defect_rate: float = 0.5,
    unavailable_rate: float = 0.0,
    parameters: VerificationParameters | None = None,
    forced_reference_bad: bool | None = None,
) -> dict[str, Any]:
    """Simulate a paired synthetic verification cohort.

    Candidate ground truth and opportunity availability are keyed by
    ``(seed, trial)`` independently of the reference mode, so independent
    and shared-reference runs compare the same synthetic candidates.
    """
    trials = _trials(trials)
    seed = _seed(seed)
    if reference_mode not in REFERENCE_MODES:
        raise ValueError(f"reference_mode must be one of {REFERENCE_MODES}")
    defect_rate = _probability(defect_rate, "defect_rate")
    unavailable_rate = _probability(unavailable_rate, "unavailable_rate")
    params = parameters if parameters is not None else VerificationParameters()
    if not isinstance(params, VerificationParameters):
        raise TypeError("parameters must be a VerificationParameters value")

    metrics = {
        "check_1": _empty_metrics(),
        "check_2": _empty_metrics(),
        "dual": _empty_metrics(),
    }
    good_count = 0
    defective_count = 0
    unavailable_count = 0
    bad_reference_member_draws = 0

    for trial in range(trials):
        truth_rng = Random(derive_seed(seed, "verification-truth", trial))
        ground_truth_good = truth_rng.random() >= defect_rate
        available = truth_rng.random() >= unavailable_rate

        assess_rng = Random(
            derive_seed(seed, "verification", reference_mode, trial)
        )
        record = assess_candidate(
            ground_truth_good=ground_truth_good,
            reference_mode=reference_mode,
            rng=assess_rng,
            parameters=params,
            forced_reference_bad=forced_reference_bad,
            available=available,
        )
        if ground_truth_good:
            good_count += 1
        else:
            defective_count += 1
        if not available:
            unavailable_count += 1
        bad_reference_member_draws += sum(record.reference_bad_flags)

        decisions = {
            "check_1": record.check_accepts[0],
            "check_2": record.check_accepts[1],
            "dual": record.dual_accept,
        }
        for rule, accepted in decisions.items():
            outcome = classify_outcome(
                ground_truth_good=ground_truth_good,
                accepted=accepted,
                available=available,
            )
            for key in OUTCOME_KEYS:
                if outcome[key]:
                    metrics[rule][key] += 1

    rates = {}
    for rule, counts in metrics.items():
        rates[rule] = {
            "false_accept": (
                counts["false_accept"] / defective_count
                if defective_count
                else 0.0
            ),
            "false_reject": (
                counts["false_reject"] / good_count if good_count else 0.0
            ),
            "missed_opportunity": (
                counts["missed_opportunity"] / good_count if good_count else 0.0
            ),
        }

    return {
        "synthetic": True,
        "reference_mode": reference_mode,
        "trials": trials,
        "defect_rate": defect_rate,
        "unavailable_rate": unavailable_rate,
        "reference_bad_probability": params.reference_bad_probability,
        "forced_reference_bad": forced_reference_bad,
        "groups": ASSESSMENT_GROUP_SIZES,
        "good_count": good_count,
        "defective_count": defective_count,
        "unavailable_count": unavailable_count,
        "reference_bad_member_draws": bad_reference_member_draws,
        "metrics": metrics,
        "rates": rates,
    }


def compare_five_member_checks(
    trials: int,
    seed: int,
    *,
    defect_rate: float = 0.5,
    unavailable_rate: float = 0.0,
    parameters: VerificationParameters | None = None,
    forced_reference_bad: bool | None = None,
) -> dict[str, Any]:
    """Compare both five-member checks under independent and shared references."""
    trials = _trials(trials)
    seed = _seed(seed)
    independent = simulate_verification_cohort(
        trials,
        seed,
        "independent",
        defect_rate=defect_rate,
        unavailable_rate=unavailable_rate,
        parameters=parameters,
        forced_reference_bad=forced_reference_bad,
    )
    shared_bad = simulate_verification_cohort(
        trials,
        seed,
        "shared_bad",
        defect_rate=defect_rate,
        unavailable_rate=unavailable_rate,
        parameters=parameters,
        forced_reference_bad=forced_reference_bad,
    )
    deltas = {}
    for rule in ("check_1", "check_2", "dual"):
        for key in ("false_accept", "false_reject", "missed_opportunity"):
            deltas[f"{rule}_{key}_shared_minus_independent"] = (
                shared_bad["metrics"][rule][key]
                - independent["metrics"][rule][key]
            )
    return {
        "synthetic": True,
        "trials": trials,
        "groups": ASSESSMENT_GROUP_SIZES,
        "defect_rate": defect_rate,
        "unavailable_rate": unavailable_rate,
        "independent": independent,
        "shared_bad": shared_bad,
        "deltas": deltas,
    }
