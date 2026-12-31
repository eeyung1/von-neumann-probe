"""Analytical V5.0 anchors from BLUEPRINT_V5 and research/v5/study.json.

The functions here are independent numerical checks of the frozen analytical
model: assigned yields and effort, opportunity probability, recovery terminal
counts and the linear single-opportunity benchmark. They exclude shared
causes, donor penalties and defects. Only the standard library is used.
"""

from math import comb, fsum, isfinite, log

GENERATIONS = 6
SLOTS = 126
TERMINALS = 2 ** GENERATIONS
TARGET = 50

BASELINE_YIELD = 0.98
BETA = 1.0
PROTECTED_YIELD = 0.9995
ORDINARY_YIELD = 0.995

# V5 protection prefixes. P0/P3/P4/P5 use the V4 hybrid prefix of four slots.
POLICY_PROTECTED_SLOTS = {
    "P0": 4,
    "P1": 6,
    "P2": 7,
    "P3": 4,
    "P4": 4,
    "P5": 4,
    "P6": 7,
}
RECOVERY_CAPS = (2, 4, 8, 16)


def _check_probability(value, name="probability"):
    if not 0.0 <= value <= 1.0:
        raise ValueError(f"{name} must lie in [0, 1]")


def g6_yield(protected_slots):
    """Equal-effort G6 yield y6(n) from BLUEPRINT_V5 section 2."""
    if isinstance(protected_slots, bool) or not isinstance(protected_slots, int):
        raise ValueError("Protected slot count must be an integer")
    if not 0 <= protected_slots <= 62:
        raise ValueError("Protected slot count must lie in 0..62")
    return 1.0 - 0.005 * 10 ** ((protected_slots - 4) / 64)


def slot_yields(protected_slots):
    """Breadth-first yields for ordinals 1..126 (nodes 2..127)."""
    if isinstance(protected_slots, bool) or not isinstance(protected_slots, int):
        raise ValueError("Protected slot count must be an integer")
    if not 0 <= protected_slots <= 62:
        raise ValueError("Protected slot count must lie in 0..62")
    return (
        (PROTECTED_YIELD,) * protected_slots
        + (ORDINARY_YIELD,) * (62 - protected_slots)
        + (g6_yield(protected_slots),) * (SLOTS - 62)
    )


def policy_yields(policy):
    """Return the 126 breadth-first assigned yields for a V5 policy."""
    try:
        protected_slots = POLICY_PROTECTED_SLOTS[policy]
    except KeyError as exc:
        raise ValueError(f"Unknown policy {policy!r}") from exc
    return slot_yields(protected_slots)


def _validate_yields(yields, *, strict=False):
    if len(yields) != SLOTS:
        raise ValueError("Supply 126 slot probabilities")
    upper_ok = (lambda y: 0.0 <= y < 1.0) if strict else (lambda y: 0.0 <= y <= 1.0)
    if not all(upper_ok(y) for y in yields):
        bound = "[0, 1)" if strict else "[0, 1]"
        raise ValueError(f"Slot probabilities must lie in {bound}")


def convolve(a, b):
    """Convolve two probability-generating polynomials."""
    if not a or not b:
        raise ValueError("Polynomials must be non-empty")
    result = [0.0] * (len(a) + len(b) - 1)
    for i, x in enumerate(a):
        if x:
            for j, y in enumerate(b):
                if y:
                    result[i + j] += x * y
    return result


def slot_distribution(yields):
    """Return P(K=k) from breadth-first slot yields, founder excluded."""
    yields = tuple(yields)
    _validate_yields(yields)

    def subtree(node):
        if node >= 2 ** GENERATIONS:
            return [0.0, 1.0]
        result = [1.0]
        for child in (2 * node, 2 * node + 1):
            y = yields[child - 2]
            branch = [y * p for p in subtree(child)]
            branch[0] += 1.0 - y
            result = convolve(result, branch)
        return result

    return subtree(1)


def slot_nominal_probability(yields):
    """Nominal P(K >= 50) from the slot polynomial."""
    return fsum(slot_distribution(yields)[TARGET:])


def _depth_bounds(depth):
    start = 2 ** depth - 2
    stop = 2 ** (depth + 1) - 2
    return start, stop


def _uniform_generation(yields, depth):
    start, stop = _depth_bounds(depth)
    segment = yields[start:stop]
    return all(y == segment[0] for y in segment)


def _live_step(distribution, success):
    """One binary generation: if k parents live, draw Binomial(2k, success)."""
    _check_probability(success, "slot yield")
    result = [0.0] * (2 * (len(distribution) - 1) + 1)
    rows = {}
    for parents, mass in enumerate(distribution):
        if not mass:
            continue
        row = rows.get(parents)
        if row is None:
            n = 2 * parents
            row = [
                comb(n, k) * success ** k * (1.0 - success) ** (n - k)
                for k in range(n + 1)
            ]
            rows[parents] = row
        for children, probability in enumerate(row):
            result[children] += mass * probability
    return result


def _advance_masks(masks, yields, depth):
    """Advance an exact live-node bitmask distribution one early generation."""
    start, _ = _depth_bounds(depth)
    parents = 1 << (depth - 1)
    result = {}
    for mask, mass in masks.items():
        partial = {0: mass}
        for parent in range(parents):
            if not mask & (1 << parent):
                continue
            child0 = 2 * parent
            child1 = child0 + 1
            y0 = yields[start + child0]
            y1 = yields[start + child1]
            bit0 = 1 << child0
            bit1 = 1 << child1
            outcomes = (
                (0, (1.0 - y0) * (1.0 - y1)),
                (bit0, y0 * (1.0 - y1)),
                (bit1, (1.0 - y0) * y1),
                (bit0 | bit1, y0 * y1),
            )
            updated = {}
            for current, current_mass in partial.items():
                for bits, probability in outcomes:
                    new_mask = current | bits
                    updated[new_mask] = updated.get(new_mask, 0.0) + current_mass * probability
            partial = updated
        for final_mask, final_mass in partial.items():
            result[final_mask] = result.get(final_mask, 0.0) + final_mass
    return result


def live_count_distribution(yields):
    """Terminal-count law via live-count recurrence instead of tree polynomials.

    Early generations with mixed slot yields are tracked by exact live-node
    masks; from the first generation that is uniform onward, each generation
    maps k live parents to Binomial(2k, yield) live children.
    """
    yields = tuple(yields)
    _validate_yields(yields)
    cut = None
    for depth in range(1, GENERATIONS + 1):
        if all(_uniform_generation(yields, d) for d in range(depth, GENERATIONS + 1)):
            cut = depth
            break
    if cut is None:
        raise ValueError("Live-count recurrence needs uniform yields from some generation")

    masks = {1: 1.0}  # founder node 1 alive at depth 0
    for depth in range(1, cut):
        masks = _advance_masks(masks, yields, depth)

    distribution = [0.0] * ((1 << (cut - 1)) + 1)
    for mask, mass in masks.items():
        distribution[mask.bit_count()] += mass

    for depth in range(cut, GENERATIONS + 1):
        start, _ = _depth_bounds(depth)
        distribution = _live_step(distribution, yields[start])
    return distribution


def live_count_nominal_probability(yields):
    """Nominal P(K >= 50) from the live-count recurrence."""
    return fsum(live_count_distribution(yields)[TARGET:])


def slot_effort(yield_probability):
    """Effort x_i for yield y_i under the baseline curve and beta."""
    if not 0.0 <= yield_probability < 1.0:
        raise ValueError("Yield must lie in [0, 1)")
    return log((1.0 - BASELINE_YIELD) / (1.0 - yield_probability)) / BETA


def path_reach(yields):
    """L_i path-products for ordinals 1..126, founder excluded."""
    yields = tuple(yields)
    _validate_yields(yields)
    reach = [0.0] * SLOTS
    for index, y in enumerate(yields):
        node = index + 2
        parent = node // 2
        parent_reach = 1.0 if parent == 1 else reach[parent - 2]
        reach[index] = parent_reach * y
    return reach


def reserved_effort(yields):
    """Planned effort sum x_i over all 126 slots."""
    return fsum(slot_effort(y) for y in yields)


def expected_consumed_effort(yields):
    """Expected consumed effort sum L_parent(i) x_i over all 126 slots."""
    yields = tuple(yields)
    reach = path_reach(yields)
    terms = []
    for index, y in enumerate(yields):
        node = index + 2
        parent = node // 2
        parent_reach = 1.0 if parent == 1 else reach[parent - 2]
        terms.append(parent_reach * slot_effort(y))
    return fsum(terms)


def expected_attempts(yields):
    """Expected attempts sum L_parent(i) over all 126 slots."""
    reach = path_reach(yields)
    terms = []
    for index in range(SLOTS):
        node = index + 2
        parent = node // 2
        terms.append(1.0 if parent == 1 else reach[parent - 2])
    return fsum(terms)


def expected_builds(yields):
    """Expected successful builds sum L_i over all 126 slots."""
    return fsum(path_reach(yields))


def effort_report(yields):
    """Return the four effort quantities listed in BLUEPRINT_V5 section 2."""
    yields = tuple(yields)
    reach = path_reach(yields)
    parent_reach = [
        1.0 if (index + 2) // 2 == 1 else reach[((index + 2) // 2) - 2]
        for index in range(SLOTS)
    ]
    effort = [slot_effort(y) for y in yields]
    return {
        "reserved_effort": fsum(effort),
        "expected_consumed_effort": fsum(pr * x for pr, x in zip(parent_reach, effort)),
        "expected_attempts": fsum(parent_reach),
        "expected_builds": fsum(reach),
    }


def eligibility_probability(
    protected_yield=PROTECTED_YIELD, ordinary_yield=ORDINARY_YIELD
):
    """P(E): both G1 builds succeed and exactly one of four G2 builds fails."""
    h = protected_yield
    p = ordinary_yield
    _check_probability(h, "protected yield")
    _check_probability(p, "ordinary yield")
    # Equivalent to h^4 p^2 [2(1-h)/h + 2(1-p)/p] without division by zero.
    return fsum((2.0 * h ** 3 * (1.0 - h) * p ** 2,
                 2.0 * h ** 4 * p * (1.0 - p)))


def normal_level_polynomials(success=ORDINARY_YIELD, levels=4):
    """Return F_0..F_levels for independent binary branching with yield p."""
    _check_probability(success, "slot yield")
    if isinstance(levels, bool) or not isinstance(levels, int) or levels < 0:
        raise ValueError("Levels must be a non-negative integer")
    polynomials = [[0.0, 1.0]]
    for _ in range(levels):
        inner = [success * x for x in polynomials[-1]]
        inner[0] += 1.0 - success
        polynomials.append(convolve(inner, inner))
    return polynomials


def _recovery_level(cap):
    if isinstance(cap, bool) or not isinstance(cap, int) or cap not in RECOVERY_CAPS:
        raise ValueError("Recovery cap must be one of 2, 4, 8 or 16")
    return cap.bit_length() - 1


def restored_branch_polynomial(cap, success=ORDINARY_YIELD):
    """G_m(z): 4-d single-slot successes, then d binary levels."""
    d = _recovery_level(cap)
    f_d = normal_level_polynomials(success, levels=d)[d]
    single_slots = 4 - d
    survive = success ** single_slots
    branch = [survive * x for x in f_d]
    branch[0] += 1.0 - survive
    return branch


def restored_branch_live_count(cap, success=ORDINARY_YIELD):
    """G_m distribution from explicit single-slot chain and live-count draws."""
    d = _recovery_level(cap)
    _check_probability(success, "slot yield")
    single_slots = 4 - d
    distribution = [0.0, 1.0]  # one live parent before binary levels
    for _ in range(d):
        distribution = _live_step(distribution, success)
    branch = [success ** single_slots * x for x in distribution]
    branch[0] += 1.0 - success ** single_slots
    return branch


def recovery_distribution_polynomial(cap, success=ORDINARY_YIELD):
    """Terminal-count polynomial F_4(z)^3 G_m(z) after a successful intervention."""
    f4 = normal_level_polynomials(success, levels=4)[4]
    three_parents = convolve(convolve(f4, f4), f4)
    return convolve(three_parents, restored_branch_polynomial(cap, success))


def recovery_distribution_live_count(cap, success=ORDINARY_YIELD):
    """Convolution of three normal parents with the restored branch count law."""
    _check_probability(success, "slot yield")
    # Three surviving G2 parents: four draws of Binomial(2k, p) for G3..G6.
    distribution = [0.0, 0.0, 0.0, 1.0]
    for _ in range(GENERATIONS - 2):
        distribution = _live_step(distribution, success)
    return convolve(distribution, restored_branch_live_count(cap, success))


def recovery_q_polynomial(cap, success=ORDINARY_YIELD):
    """q_m = P(K >= 50 | E, successful intervention), slot polynomials."""
    return fsum(recovery_distribution_polynomial(cap, success)[TARGET:])


def recovery_q_live_count(cap, success=ORDINARY_YIELD):
    """q_m = P(K >= 50 | E, successful intervention), live-count recurrence."""
    return fsum(recovery_distribution_live_count(cap, success)[TARGET:])


def nominal_with_recovery(p0_probability, eligible_probability, q, eta):
    """Linear benchmark r_m(eta) = a0 + P(E) eta q_m."""
    _check_probability(p0_probability, "P0 probability")
    _check_probability(eligible_probability, "eligibility probability")
    _check_probability(q, "q")
    if not isfinite(eta):
        raise ValueError("eta must be finite")
    return p0_probability + eligible_probability * eta * q


def break_even_eta(p0_probability, p2_probability, eligible_probability, q):
    """Break-even eta*_m = (a2 - a0) / [P(E) q_m]."""
    _check_probability(p0_probability, "P0 probability")
    _check_probability(p2_probability, "P2 probability")
    _check_probability(eligible_probability, "eligibility probability")
    _check_probability(q, "q")
    denominator = eligible_probability * q
    if denominator == 0.0:
        raise ValueError("Break-even denominator must be positive")
    return (p2_probability - p0_probability) / denominator
