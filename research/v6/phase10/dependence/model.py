"""Exploratory sensitivity to nonrandom assignment of clearance capacity."""
from functools import lru_cache
from itertools import product

import numpy as np
from scipy.optimize import linprog

from ..audit.polytope import DESIGN, MODES, STATES

D, LAM, Q = DESIGN
T = .98-Q
HIGH = .2
STARTS = np.array([(1-T)**2, 2*T*(1-T), T*T])
# Each row combines the realized primary, backup and shutdown state, yield
# group (1 = high build loss) and number of potential emergency starts.
CELLS = tuple((a, b, h, g, k) for a, b, h in STATES for g in range(2)
              for k in range(1 if h else 3))
CASES = ("baseline", "quality", "pair", "relocation", "joint", "unrestricted")


def service(a, b, k):
    if a+b == 0:
        return "two"
    if a+b == 1:
        return "mixed" if k else "one"
    return "island" if k == 2 else None


@lru_cache(None)
def system(p, case):
    """Return linear constraints and the baseline mapping for a fixed outage law."""
    if case not in CASES or not 0 <= p <= 1:
        raise ValueError("invalid stress case or backup marginal")
    a, b, h = np.array(STATES, dtype=float).T
    A, B, H, G, K = np.array(CELLS).T
    eq = []
    rhs = []

    def add(y, value=0., pi=None):
        eq.append(np.r_[np.zeros(8) if pi is None else pi, y])
        rhs.append(value)

    # pi describes the dependent component of the original eight-state LP.
    zeros = np.zeros(len(CELLS))
    add(zeros, 1., np.ones(8))
    add(zeros, p, b)
    add(zeros, D, h)
    ub = np.array([np.r_[a, zeros], np.r_[a*(p-b), zeros]])
    baseline = np.zeros((len(CELLS), 8))
    for primary, backup, down in STATES:
        same = (a == primary) & (b == backup)
        actual = same*((1-LAM)*(D if down else 1-D)+LAM*(h == down))
        idx = (A == primary) & (B == backup) & (H == down)
        add(idx, pi=-actual)
        for j in np.flatnonzero(idx):
            baseline[j] = actual*(HIGH if G[j] else 1-HIGH)*(1 if down else STARTS[K[j]])
        if not down and case in ("baseline", "quality", "pair"):
            for group in (0, 1):
                part = idx & (G == group)
                if case == "pair":
                    # Preserve each path's availability, allow non-independent starts.
                    add(part*(K-2*T))
                else:
                    for k in (0, 2):
                        add(part*((K == k)-STARTS[k]))
    if case in ("quality", "joint", "unrestricted"):
        add(G, HIGH)
    else:
        # Yield group independent of both outages and starts.
        for primary, backup, down, group, k in CELLS:
            if group == 1:
                continue
            add(((A == primary) & (B == backup) & (H == down) & (K == k))*(G-HIGH))
    if case in ("relocation", "joint"):
        # Keep the full distribution of potential starts when H=0.
        for k in (0, 2):
            add((H == 0) & (K == k), (1-D)*STARTS[k])
    if case == "unrestricted":
        add((H == 0)*K, (1-D)*2*T)
    return np.array(eq), np.array(rhs), ub, baseline


def solve(p, rates, case, fraction=1., *, witness=False):
    """Minimize a mixture with the SAME regular outage law in both components."""
    if not 0 <= fraction <= 1 or len(rates) != 2 or any(
            not 0 <= row[m] <= 1 for row in rates for m in MODES):
        raise ValueError("invalid stress fraction or conditional probabilities")
    eq, rhs, ub, baseline = system(p, case)
    cost = np.array([rates[g].get(service(a, b, k), 0.) for a, b, h, g, k in CELLS])
    objective = np.r_[(1-fraction)*(cost @ baseline), fraction*cost]
    fit = linprog(objective, A_eq=eq, b_eq=rhs, A_ub=ub, b_ub=[.02, 0.], method="highs",
                  options={"primal_feasibility_tolerance": 1e-9, "dual_feasibility_tolerance": 1e-9})
    if not fit.success:
        raise RuntimeError(fit.message)
    pi, y = fit.x[:8], fit.x[8:]
    effective = (1-fraction)*(baseline @ pi) + fraction*y
    if (max(abs(eq @ fit.x-rhs)) > 1e-8 or max(ub @ fit.x-[.02, 0.]) > 1e-8
            or min(fit.x) < -1e-8 or abs(effective @ cost-fit.fun) > 1e-9):
        raise ValueError("infeasible allocation or objective mismatch")
    return (fit.fun, pi, effective) if witness else fit.fun
