"""Shared enums and dataclasses used across the engine (IDF context vector, §112)."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class DriftType(str, Enum):
    """Drift-type classifier output categories (§108)."""

    STABLE = "stable"
    BIAS = "bias_drift"
    STEP = "step_change"
    CYCLICAL = "cyclical"
    NOISE = "noise"


class LifecycleStage(str, Enum):
    """Lifecycle-stage estimator output (§110)."""

    EARLY = "early"
    MID = "mid"
    LATE = "late"


class Strategy(str, Enum):
    """Candidate correction strategies available to the strategy-selection module (§116)."""

    NO_ACTION = "no_action"
    NUDGE = "nudge"
    PATCH = "patch"
    RETRAIN = "retrain"


# Strategies whose outcome must be autonomously self-verified before being
# trusted as the twin's new baseline (§120). no_action / nudge are lightweight
# and reversible-by-nature, so they are not "committed".
COMMITTED_STRATEGIES = {Strategy.PATCH, Strategy.RETRAIN}


@dataclass
class ContextVector:
    """Compact per-cycle context conditioning all downstream decisions (§112)."""

    drift_type: DriftType
    confidence: float
    lifecycle_stage: LifecycleStage
    lifecycle_progress: float  # 0.0-1.0 continuous signal underlying the discretized stage


@dataclass
class ProvenanceEntry:
    """One row of the audit ledger (§122)."""

    cycle: int
    residual_signature: list[float]
    drift_type: DriftType
    confidence: float
    lifecycle_stage: LifecycleStage
    strategy: Strategy
    parameter_before: float
    parameter_delta: float
    committed: bool
    outcome: str = "pending"  # "pending" | "confirmed" | "reverted" | "n/a"
    verify_cycle: int | None = None
    pre_error: float | None = None
    post_error: float | None = None
    reward: float | None = None
