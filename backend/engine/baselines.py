"""Naive baseline correction strategies (configs A, B, C from the IDF's
Experimental Validation) used for comparison against the proposed engine (D)."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np


@dataclass
class BaselineResult:
    label: str
    trajectory: np.ndarray
    reverts: int = 0
    retrains: int = 0


def run_no_correction(sensor_values: np.ndarray, initial_parameter: float) -> BaselineResult:
    """Config A: parameter frozen at its initial value for the entire run."""
    trajectory = np.full(len(sensor_values), initial_parameter)
    return BaselineResult(label="A: No Correction", trajectory=trajectory)


def run_always_full_retrain(
    sensor_values: np.ndarray,
    initial_parameter: float,
    window: int = 20,
    threshold: float = 0.3,
    cooldown_cycles: int = 15,
) -> BaselineResult:
    """Config B: naive system with no classification — whenever the average
    residual over a rolling window exceeds a fixed threshold, resynchronize
    fully to that window's average. A cooldown is applied after retraining
    (the IDF notes this baseline diverges without one)."""
    n = len(sensor_values)
    trajectory = np.zeros(n)
    param = initial_parameter
    retrains = 0
    cooldown = 0
    history: list[float] = []

    for i in range(n):
        residual = sensor_values[i] - param
        history.append(residual)
        if len(history) > window:
            history.pop(0)

        if cooldown > 0:
            cooldown -= 1
        elif len(history) >= window and abs(np.mean(history)) > threshold:
            param = float(np.mean(sensor_values[max(0, i - window + 1) : i + 1]))
            retrains += 1
            cooldown = cooldown_cycles
            history = []

        trajectory[i] = param

    return BaselineResult(label="B: Always Full Retrain", trajectory=trajectory, retrains=retrains)


def run_always_incremental(
    sensor_values: np.ndarray, initial_parameter: float, nudge_fraction: float = 0.15
) -> BaselineResult:
    """Config C: small fixed proportional nudge toward the current residual
    at every single time step, regardless of drift type."""
    n = len(sensor_values)
    trajectory = np.zeros(n)
    param = initial_parameter
    for i in range(n):
        residual = sensor_values[i] - param
        param += nudge_fraction * residual
        trajectory[i] = param
    return BaselineResult(label="C: Always Incremental", trajectory=trajectory)
