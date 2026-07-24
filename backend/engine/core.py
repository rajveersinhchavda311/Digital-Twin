"""Drift-Correction Engine — orchestrates one pass through FIG. 2's cycle.

Wires together: Sensor Interface (§102, external — caller supplies readings),
Residual Computation Unit (§106), Drift-Type Classifier (§108), Lifecycle-
Stage Estimator (§110), Context Vector Construction (§112), Confidence-Gated
Autonomy Tier Selector (§114), Contextual Strategy-Selection Module (§116),
Correction Application Module (§118), Self-Verification & Revert Watchdog
(§120), and the Provenance & Audit Ledger (§122).
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field

from .bandit import ContextualBandit
from .classifier import DriftClassifier
from .confidence_gate import ConfidenceGate
from .correction import apply_correction
from .lifecycle import LifecycleEstimator
from .types import COMMITTED_STRATEGIES, ContextVector, ProvenanceEntry, Strategy
from .watchdog import SelfVerifyRevertWatchdog


@dataclass
class CycleResult:
    cycle: int
    sensor_value: float
    twin_prediction: float
    residual: float
    context: ContextVector
    strategy: Strategy
    delta_applied: float
    twin_parameter_after: float
    committed: bool
    verification: dict | None = None  # populated only on the cycle a pending correction resolves


class DriftCorrectionEngine:
    def __init__(
        self,
        initial_parameter: float,
        rated_life_cycles: int = 1000,
        window_size: int = 40,
        confidence_floor: float = 0.4,
        confidence_silent_floor: float = 0.75,
        verify_after_cycles: int = 20,
        improvement_threshold: float = 0.15,
        bandit_epsilon: float = 0.15,
        seed: int | None = None,
    ):
        self.twin_parameter = initial_parameter
        self.classifier = DriftClassifier(window_size=window_size)
        self.lifecycle = LifecycleEstimator(rated_life_cycles=rated_life_cycles)
        self.gate = ConfidenceGate(floor=confidence_floor, silent_floor=confidence_silent_floor)
        self.bandit = ContextualBandit(epsilon=bandit_epsilon, seed=seed)
        self.watchdog = SelfVerifyRevertWatchdog(
            verify_after_cycles=verify_after_cycles, improvement_threshold=improvement_threshold
        )

        self.window_size = window_size
        self._residual_history: deque[float] = deque(maxlen=window_size)
        self.cycle = 0
        self.ledger: list[ProvenanceEntry] = []
        self.retrain_count = 0
        self.revert_count = 0

    def step(self, sensor_value: float) -> CycleResult:
        """Run one full pass of FIG. 2 for a single new sensor reading."""
        self.cycle += 1
        twin_prediction = self.twin_parameter

        # §106 — residual computation
        residual = sensor_value - twin_prediction
        self._residual_history.append(residual)
        self.classifier.update_noise_floor(abs(residual))

        # §108 — drift classification
        drift_type, confidence = self.classifier.classify(list(self._residual_history))

        # §110/§112 — lifecycle stage + context vector
        stage, progress = self.lifecycle.stage(self.cycle)
        context = ContextVector(
            drift_type=drift_type,
            confidence=confidence,
            lifecycle_stage=stage,
            lifecycle_progress=progress,
        )

        # §120 (part 1) — a pending committed correction blocks new committed actions
        restrict_to_safe = self.gate.restrict_to_safe(confidence) or self.watchdog.has_pending

        # §116 — strategy selection
        strategy = self.bandit.select(drift_type, stage, restrict_to_safe=restrict_to_safe)

        # §118 — apply correction
        delta = apply_correction(self.twin_parameter, residual, strategy, progress)
        param_before = self.twin_parameter
        self.twin_parameter += delta

        committed = strategy in COMMITTED_STRATEGIES
        if strategy == Strategy.RETRAIN:
            self.retrain_count += 1

        entry = ProvenanceEntry(
            cycle=self.cycle,
            residual_signature=list(self._residual_history)[-10:],
            drift_type=drift_type,
            confidence=confidence,
            lifecycle_stage=stage,
            strategy=strategy,
            parameter_before=param_before,
            parameter_delta=delta,
            committed=committed,
            outcome="n/a" if not committed else "pending",
        )
        self.ledger.append(entry)

        verification_result = None
        if committed:
            # §120 — snapshot pre-correction state for potential later reversal
            self.watchdog.open(
                entry=entry,
                snapshot_parameter=param_before,
                applied_at_cycle=self.cycle,
                pre_window_errors=list(self._residual_history)[:-1][-self.watchdog.verify_after_cycles:] or [residual],
            )

        # §120 — resolve any verification whose window has elapsed
        if self.watchdog.ready(self.cycle):
            post_errors = list(self._residual_history)[-self.watchdog.verify_after_cycles:]
            outcome = self.watchdog.resolve(post_errors)
            verification_result = self._apply_verification_outcome(outcome)

        return CycleResult(
            cycle=self.cycle,
            sensor_value=sensor_value,
            twin_prediction=twin_prediction,
            residual=residual,
            context=context,
            strategy=strategy,
            delta_applied=delta,
            twin_parameter_after=self.twin_parameter,
            committed=committed,
            verification=verification_result,
        )

    def _apply_verification_outcome(self, outcome) -> dict:
        # Find the most recent still-pending ledger entry to resolve.
        target = None
        for e in reversed(self.ledger):
            if e.outcome == "pending":
                target = e
                break
        if target is None:
            return {}

        target.pre_error = outcome.pre_error
        target.post_error = outcome.post_error
        target.reward = outcome.reward
        target.verify_cycle = self.cycle

        if outcome.confirmed:
            target.outcome = "confirmed"
        else:
            target.outcome = "reverted"
            self.revert_count += 1
            self.twin_parameter = outcome.restored_parameter

        self.bandit.update(target.drift_type, target.lifecycle_stage, target.strategy, outcome.reward)

        return {
            "resolved_cycle": target.cycle,
            "confirmed": outcome.confirmed,
            "pre_error": outcome.pre_error,
            "post_error": outcome.post_error,
            "reward": outcome.reward,
        }

    def summary(self) -> dict:
        return {
            "cycle": self.cycle,
            "twin_parameter": self.twin_parameter,
            "retrain_count": self.retrain_count,
            "revert_count": self.revert_count,
            "committed_count": sum(1 for e in self.ledger if e.committed),
            "bandit_values": self.bandit.snapshot(),
        }
