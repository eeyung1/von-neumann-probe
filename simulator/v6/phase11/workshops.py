"""Reusable lines. Events are indexed by mission, boundary and ordinal."""
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Policy:
    initial: int
    retain: float = 1.
    success: float = 1.
    late: float = 0.
    fatal: float = 0.
    batch: bool = False

    def __post_init__(self):
        if type(self.initial) is not int or not 1 <= self.initial <= 32:
            raise ValueError("initial lines must be in 1..32")
        if type(self.batch) is not bool or any(type(p) not in (float, int) or not 0 <= p <= 1
                                              for p in (self.retain, self.success, self.late, self.fatal)):
            raise ValueError("invalid workshop assumption")


@dataclass(frozen=True)
class Events:
    retention: np.ndarray
    commissioning: np.ndarray
    delay: np.ndarray
    blackout: np.ndarray


def draws(seed, block, n):
    # At most 65 prior releases, 32 additions and 32 initial lines.
    out = []
    for g in range(5):
        rng = np.random.default_rng([seed, block, 11, g])
        out.append(Events(rng.random((n, 64)), rng.random((n, 32)),
                          rng.random((n, 32)), rng.random(n)))
    return out


def count_below(uniforms, counts, threshold):
    if threshold == 1:
        return counts.copy()
    if threshold == 0:
        return np.zeros_like(counts)
    return ((uniforms < threshold) & (np.arange(uniforms.shape[1]) < counts[:, None])).sum(axis=1)


class Fleet:
    def __init__(self, policy, n):
        self.policy = policy
        self.active = np.full(n, policy.initial)
        self.pending = np.zeros(n, int)
        self.credit = np.zeros(n, int)
        self.deferred = np.zeros(n, int)
        self.destroyed = np.zeros(n, bool)
        self.attempts = np.zeros(n, int)
        self.added = np.zeros(n, int)
        self.blocked = np.zeros(n, int)

    def allocate(self, ready, lag):
        """Use only observable readiness, breaking equal release times by parent ID."""
        shortage = np.maximum(0, ready.sum(axis=1)-self.active)
        self.blocked += shortage
        limited = shortage > 0
        if not limited.any():
            return ready
        served = ready.copy()
        order = np.argsort(np.where(ready[limited], lag[limited], np.inf), kind="stable")
        rank = np.argsort(order, kind="stable")
        served[limited] &= rank < self.active[limited, None]
        return served

    def advance(self, live, lag, event):
        """One post-build transition. No access to latent defect labels."""
        p = self.policy
        self.destroyed |= event.blackout < p.fatal
        # Late parent completions release credit one boundary later. A credit
        # can be consumed only once, even if commissioning fails.
        available = self.credit+self.deferred+(live & (lag <= 0)).sum(axis=1)
        self.deferred = (live & (lag > 0)).sum(axis=1)
        proposals, self.credit = divmod(available, 2)
        proposals[self.destroyed] = 0
        self.attempts += proposals
        kept = count_below(event.retention, self.active, p.retain)
        if p.batch:
            new = proposals*(event.commissioning[:, 0] < p.success)
        else:
            new = count_below(event.commissioning, proposals, p.success)
        delayed = count_below(event.delay, new, p.late)
        incoming = self.pending+new-delayed
        incoming[self.destroyed] = 0
        self.added += incoming
        self.active = kept+incoming
        self.pending = delayed
        for value in (self.active, self.pending, self.credit, self.deferred):
            value[self.destroyed] = 0
