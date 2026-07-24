"""Correction Application Module (§118).

Applies the strategy selected by the bandit to the twin's internal parameter,
scaled by the asset's lifecycle-stage gain, and bounded to a maximum
permitted step for the two most consequential (committed) strategies so that
no single correction can move the twin's state beyond a pre-set safety limit.
"""

from __future__ import annotations

from .lifecycle import LifecycleEstimator
from .types import Strategy

MAX_STEP = {
    Strategy.NO_ACTION: 0.0,
    Strategy.NUDGE: 0.15,
    Strategy.PATCH: 0.6,
    Strategy.RETRAIN: 1.5,
}

# Fraction of the observed residual that a strategy attempts to close in one shot.
CLOSE_FRACTION = {
    Strategy.NO_ACTION: 0.0,
    Strategy.NUDGE: 0.10,
    Strategy.PATCH: 0.55,
    Strategy.RETRAIN: 1.0,
}


def apply_correction(
    twin_parameter: float,
    residual: float,
    strategy: Strategy,
    lifecycle_progress: float,
) -> float:
    """Return the parameter delta to apply (step 214). Positive delta moves
    the twin's parameter toward the sensor reading."""
    if strategy == Strategy.NO_ACTION:
        return 0.0

    gain = LifecycleEstimator.correction_gain(lifecycle_progress)
    raw_delta = residual * CLOSE_FRACTION[strategy] * gain
    max_step = MAX_STEP[strategy] * gain if strategy != Strategy.RETRAIN else MAX_STEP[strategy]

    if strategy in (Strategy.PATCH, Strategy.RETRAIN):
        # bounded safety limit — no single committed correction may exceed max_step
        raw_delta = max(-max_step, min(max_step, raw_delta))
    else:
        raw_delta = max(-MAX_STEP[Strategy.NUDGE], min(MAX_STEP[Strategy.NUDGE], raw_delta))

    return raw_delta
