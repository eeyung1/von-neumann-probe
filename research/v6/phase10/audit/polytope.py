"""Enumerate basic feasible eight-state distributions using rational arithmetic."""
from fractions import Fraction as F
from functools import lru_cache
from itertools import combinations, product
from math import fsum

STATES = tuple(product((0, 1), repeat=3))  # primary, backup, emergency shutdown
MODES = ("two", "one", "mixed", "island")
OUTAGES = dict(nominal=0., degraded=.15, severe=.4, common=.4, expensive=.4)
DESIGN = (.01, .01, .003)


def solve(equations, support):
    """Exact elimination on a candidate support. Skip rank-deficient systems."""
    a = [[F(row[k]) for k in support]+[F(rhs)] for row, rhs in equations]
    for i in range(len(a)):
        pivot = next((j for j in range(i, len(a)) if a[j][i]), None)
        if pivot is None:
            return None
        a[i], a[pivot] = a[pivot], a[i]
        a[i] = [v/a[i][i] for v in a[i]]
        for j, row in enumerate(a):
            if i != j and row[i]:
                a[j] = [x-row[i]*y for x, y in zip(row, a[i], strict=True)]
    result = [F(0)]*8
    for k, row in zip(support, a, strict=True):
        result[k] = row[-1]
    return tuple(result)


@lru_cache(None)
def distributions(p, d):
    """Three equalities plus zero, one or two binding regular-outage limits."""
    p, d = F(str(p)), F(str(d))
    if not (0 <= p <= 1 and 0 <= d <= 1):
        raise ValueError("invalid marginal")
    primary, backup, shutdown = zip(*STATES)
    equalities = [([1]*8, 1), (backup, p), (shutdown, d)]
    limits = [(primary, F(1, 50)), ([a*(p-b) for a, b, _ in STATES], 0)]
    points = set()
    for size in range(3):
        for binding in combinations(limits, size):
            system = equalities + list(binding)
            for support in combinations(range(8), len(system)):
                point = solve(system, support)
                if point is None or min(point) < 0:
                    continue
                if all(sum(v*x for v, x in zip(row, point, strict=True)) <= rhs
                       for row, rhs in limits):
                    points.add(point)
    if not points:
        raise ValueError("empty outage polytope")
    return tuple(sorted(points))


@lru_cache(None)
def weights(p, d, lam, q):
    """Project each vertex onto clearance outcomes by enumerating both starts."""
    d, lam, q = (F(str(v)) for v in (d, lam, q))
    u = F(49, 50)-q
    if not (0 <= u <= 1 and 0 <= lam <= 1):
        raise ValueError("invalid path availability or mixture")
    rows = set()
    for point in distributions(p, d):
        row = [F(0)]*4
        for (a, b, h), mass in zip(STATES, point, strict=True):
            if not mass:
                continue
            if a+b == 0:
                row[0] += mass
                continue
            down = (1-lam)*d+lam*h
            if a+b == 1:
                row[1] += mass*down
            for i, j in product((0, 1), repeat=2):
                chance = mass*(1-down)*(u if i else 1-u)*(u if j else 1-u)
                if a+b == 1:
                    row[2 if i+j else 1] += chance
                elif i+j == 2:
                    row[3] += chance
                # Fewer than two modules with zero regular service cannot reach 50.
        if min(row) < 0 or sum(row) > 1:
            raise ValueError("invalid projection")
        rows.add(tuple(row))
    return tuple(sorted(rows))


def score(x, p, design=DESIGN):
    return min(fsum(float(w)*x[m] for w, m in zip(row, MODES, strict=True))
               for row in weights(p, *design))


def check_archive():
    """Compare every mission surface with the recorded eight-state LP optimum."""
    from ..verify_evidence import read
    record = read("confirmation-results.json")
    if tuple(record["candidate"]) != DESIGN or set(record["scenarios"]) != set(OUTAGES):
        raise ValueError("candidate or scenarios changed")
    for name, p in OUTAGES.items():
        row = record["scenarios"][name]
        results = {}
        for field in ("rate", "lower", "upper"):
            x = {m: row["conditional"][m][field] for m in MODES}
            results[field] = score(x, p)
            if abs(results[field]-row["mission"][field]) > 1e-12:
                raise ValueError(f"{name} {field} mismatch")
        print(f"{name:10} {len(distributions(p, DESIGN[0])):2} vertices  "
              f"{results['rate']:.6%} [{results['lower']:.6%}, {results['upper']:.6%}]")


if __name__ == "__main__":
    check_archive()
