"""Drift-Type Classifier (§108).

Analyzes a rolling window of residual history and characterizes the current
divergence as bias drift, a step change, cyclical drift, or ordinary noise,
with a numerical confidence score. This is one illustrative implementation
(statistical tests) — the IDF explicitly notes the classifier's internal
method is not itself claimed as novel; a neural sequence classifier or
wavelet fingerprint matcher could be substituted without departing from the
invention.
"""

from __future__ import annotations

import numpy as np

from .types import DriftType


def _trend_significance(window: np.ndarray) -> tuple[float, float]:
    """Fit a linear trend and return (slope, significance in [0,1])."""
    n = len(window)
    x = np.arange(n)
    slope, intercept = np.polyfit(x, window, 1)
    fitted = slope * x + intercept
    residual_noise = window - fitted
    noise_std = np.std(residual_noise) + 1e-9
    total_change = abs(slope) * n
    # significance: how large is the fitted trend's total swing relative to noise
    significance = total_change / (noise_std * np.sqrt(n))
    return slope, float(np.clip(significance / 4.0, 0.0, 1.0))


def _step_change_significance(window: np.ndarray) -> tuple[int, float]:
    """Search for the split point that best separates window into two flat
    segments; return (split_index, significance in [0,1])."""
    n = len(window)
    best_idx, best_score = n // 2, 0.0
    global_std = np.std(window) + 1e-9
    for split in range(max(3, n // 5), n - max(3, n // 5)):
        left, right = window[:split], window[split:]
        gap = abs(np.mean(left) - np.mean(right))
        left_std = np.std(left) + 1e-9
        right_std = np.std(right) + 1e-9
        # a genuine step: large mean gap, both sides internally flat (low std)
        flatness_penalty = (left_std + right_std) / (2 * global_std)
        score = (gap / global_std) / max(flatness_penalty, 0.3)
        if score > best_score:
            best_score, best_idx = score, split
    return best_idx, float(np.clip(best_score / 6.0, 0.0, 1.0))


def _periodicity_significance(window: np.ndarray) -> float:
    """Periodogram-based hidden-periodicity test, calibrated against the
    window's own noise floor so it isn't just picking up broadband noise."""
    n = len(window)
    detrended = window - np.mean(window)
    spectrum = np.abs(np.fft.rfft(detrended)) ** 2
    if len(spectrum) < 3:
        return 0.0
    # ignore the DC component
    ac_spectrum = spectrum[1:]
    peak = np.max(ac_spectrum)
    mean_power = np.mean(ac_spectrum) + 1e-9
    # a real periodic component concentrates power in one bin far above the mean
    peak_ratio = peak / mean_power
    # Empirically, pure-noise windows of this length produce peak_ratio up to
    # ~6-8 by chance (max of ~20 roughly-exponential bins); require a wider
    # margin above that before reporting any cyclical significance, so
    # broadband noise isn't mistaken for a genuine periodic component.
    significance = (peak_ratio - 8.0) / 10.0
    return float(np.clip(significance, 0.0, 1.0))


class DriftClassifier:
    """Stateless classifier operating on a fixed-size rolling residual window."""

    def __init__(self, window_size: int = 40, noise_floor_multiplier: float = 1.5):
        self.window_size = window_size
        self.noise_floor_multiplier = noise_floor_multiplier
        # baseline noise std estimated from the stable phase; updated adaptively
        self._noise_floor = 0.05
        self._prev_residual: float | None = None

    def update_noise_floor(self, residual: float) -> None:
        """Track local sample-to-sample variability (not residual magnitude,
        which legitimately grows during genuine drift) so the noise floor
        estimates measurement jitter rather than being fooled by drift."""
        if self._prev_residual is not None:
            step_size = abs(residual - self._prev_residual)
            self._noise_floor = 0.95 * self._noise_floor + 0.05 * step_size
        self._prev_residual = residual

    def classify(self, residual_window: np.ndarray) -> tuple[DriftType, float]:
        """Return (drift_type, confidence) for the given residual window."""
        window = np.asarray(residual_window, dtype=float)
        if len(window) < max(10, self.window_size // 3):
            return DriftType.NOISE, 0.5

        # A window whose total swing (max-min) is still within the sample-to-
        # sample noise floor has nothing structured to detect at all.
        window_range = float(np.max(window) - np.min(window))
        if window_range < self.noise_floor_multiplier * self._noise_floor:
            return DriftType.NOISE, float(
                np.clip(1.0 - window_range / (self.noise_floor_multiplier * self._noise_floor + 1e-9), 0.5, 0.95)
            )

        _, trend_conf = _trend_significance(window)
        _, step_conf = _step_change_significance(window)
        cyc_conf = _periodicity_significance(window)

        candidates = {
            DriftType.STEP: step_conf,
            DriftType.BIAS: trend_conf,
            DriftType.CYCLICAL: cyc_conf,
        }
        best_type = max(candidates, key=candidates.get)
        best_conf = candidates[best_type]

        if best_conf < 0.2:
            # nothing clears a minimal bar -> treat as noise, but with modest confidence
            return DriftType.NOISE, 0.55

        return best_type, float(np.clip(best_conf, 0.05, 0.99))
