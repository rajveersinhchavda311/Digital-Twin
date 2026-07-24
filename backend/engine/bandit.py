"""Contextual Strategy-Selection Module (§116) — Novelty 1.

Treats "which correction strategy to apply" as a sequential decision problem
rather than a fixed rule. An epsilon-greedy contextual bandit maintains a
value estimate for each (drift_type, lifecycle_stage, strategy) combination,
updated from reward feedback supplied by the self-verification watchdog
(§120). This is the working prototype's exploration/exploitation scheme; the
IDF's Alternative Embodiments section notes LinUCB, a neural bandit, or
Thompson sampling could be substituted for higher-cardinality context spaces.
"""

from __future__ import annotations

import random
from collections import defaultdict

from .types import COMMITTED_STRATEGIES, DriftType, LifecycleStage, Strategy

ALL_STRATEGIES = [Strategy.NO_ACTION, Strategy.NUDGE, Strategy.PATCH, Strategy.RETRAIN]
SAFE_STRATEGIES = [Strategy.NO_ACTION, Strategy.NUDGE]

ContextKey = tuple[DriftType, LifecycleStage]


class ContextualBandit:
    def __init__(self, epsilon: float = 0.15, learning_rate: float = 0.25, seed: int | None = None):
        self.epsilon = epsilon
        self.learning_rate = learning_rate
        self._rng = random.Random(seed)
        # Q[(drift_type, lifecycle_stage)][strategy] -> running value estimate
        self._q: dict[ContextKey, dict[Strategy, float]] = defaultdict(
            lambda: {s: 0.0 for s in ALL_STRATEGIES}
        )
        self._counts: dict[ContextKey, dict[Strategy, int]] = defaultdict(
            lambda: {s: 0 for s in ALL_STRATEGIES}
        )

    def _context_key(self, drift_type: DriftType, lifecycle_stage: LifecycleStage) -> ContextKey:
        return (drift_type, lifecycle_stage)

    def select(
        self,
        drift_type: DriftType,
        lifecycle_stage: LifecycleStage,
        restrict_to_safe: bool,
    ) -> Strategy:
        """Select a strategy for the given context (step 212). If
        restrict_to_safe is True (confidence gate tripped, §114), only
        non-committed strategies are eligible regardless of learned value."""
        available = SAFE_STRATEGIES if restrict_to_safe else ALL_STRATEGIES

        if drift_type == DriftType.NOISE or drift_type == DriftType.STABLE:
            # Nothing structured detected: never spend a committed action here.
            available = [s for s in available if s not in COMMITTED_STRATEGIES]
            if not available:
                available = [Strategy.NO_ACTION]

        key = self._context_key(drift_type, lifecycle_stage)
        q_values = self._q[key]

        if self._rng.random() < self.epsilon:
            return self._rng.choice(available)

        best = max(available, key=lambda s: q_values[s])
        return best

    def update(
        self,
        drift_type: DriftType,
        lifecycle_stage: LifecycleStage,
        strategy: Strategy,
        reward: float,
    ) -> None:
        """Incremental value-estimate update from an observed reward (steps 224/226)."""
        key = self._context_key(drift_type, lifecycle_stage)
        old = self._q[key][strategy]
        self._q[key][strategy] = old + self.learning_rate * (reward - old)
        self._counts[key][strategy] += 1

    def snapshot(self) -> dict:
        """Serializable view of learned value estimates, for the dashboard."""
        return {
            f"{dt.value}|{ls.value}": {
                s.value: {"q": round(q, 4), "n": self._counts[(dt, ls)][s]}
                for s, q in strat_values.items()
            }
            for (dt, ls), strat_values in self._q.items()
        }
