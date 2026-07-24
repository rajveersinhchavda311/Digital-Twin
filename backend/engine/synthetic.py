"""Synthetic benchmark generator matching the IDF's Experimental Validation
section: a 1,000-step 'true' asset parameter passing through five phases
designed to exercise each drift category."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

# Fractional phase boundaries (of total_steps), matching the IDF's 5-phase
# design at the reference length of 1000 steps.
_PHASE_FRACTIONS = [
    ("stable", 0.0, 0.2),
    ("bias_drift", 0.2, 0.4),
    ("step_change", 0.4, 0.5),
    ("cyclical", 0.5, 0.7),
    ("noisy_sensor", 0.7, 1.0),
]


@dataclass
class SyntheticRun:
    true_value: np.ndarray
    sensor_value: np.ndarray
    phase_labels: list[str]


def phase_bounds(total_steps: int) -> list[tuple[str, int, int]]:
    """Public accessor for (name, start, end) phase boundaries at a given run length."""
    return _phase_bounds(total_steps)


def _phase_bounds(total_steps: int) -> list[tuple[str, int, int]]:
    bounds = []
    for name, f_start, f_end in _PHASE_FRACTIONS:
        start = int(round(f_start * total_steps))
        end = int(round(f_end * total_steps))
        bounds.append((name, start, end))
    return bounds


def generate_benchmark(total_steps: int = 1000, seed: int = 42) -> SyntheticRun:
    rng = np.random.default_rng(seed)
    true_value = np.zeros(total_steps)
    sensor_value = np.zeros(total_steps)
    phase_labels: list[str] = [""] * total_steps

    phases = _phase_bounds(total_steps)
    bounds = {name: (start, end) for name, start, end in phases}

    base = 5.0
    s_start, s_end = bounds["stable"]
    true_value[s_start:s_end] = base

    # bias drift: slow linear ramp
    bias_end_value = base + 2.0
    b_start, b_end = bounds["bias_drift"]
    true_value[b_start:b_end] = np.linspace(base, bias_end_value, max(1, b_end - b_start))

    # step change: sudden sustained jump
    step_value = bias_end_value + 2.0
    st_start, st_end = bounds["step_change"]
    true_value[st_start:st_end] = step_value

    # cyclical: oscillation around the post-step mean, period scaled to 1/4 of the phase
    c_start, c_end = bounds["cyclical"]
    c_len = max(1, c_end - c_start)
    period = max(4, c_len // 4)
    t = np.arange(c_len)
    true_value[c_start:c_end] = step_value + 1.0 * np.sin(2 * np.pi * t / period)

    # noisy sensor: true value stable again at the cyclical phase's mean
    n_start, n_end = bounds["noisy_sensor"]
    true_value[n_start:n_end] = step_value

    noise_std = {
        "stable": 0.05,
        "bias_drift": 0.05,
        "step_change": 0.05,
        "cyclical": 0.05,
        "noisy_sensor": 0.15,
    }
    for name, start, end in phases:
        if end <= start:
            continue
        sensor_value[start:end] = true_value[start:end] + rng.normal(
            0, noise_std[name], size=end - start
        )
        for i in range(start, end):
            phase_labels[i] = name

    return SyntheticRun(true_value=true_value, sensor_value=sensor_value, phase_labels=phase_labels)
