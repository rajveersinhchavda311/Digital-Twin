"""Lifecycle-Stage Estimator (§110).

Determines where the physical asset presently sits within its operational
lifecycle from a cumulative signal (operating cycles here), and derives the
correction-aggressiveness gain used by the Correction Application Module
(§118) — conservative early in life, assertive late in life, per the IDF's
lifecycle-scaled correction philosophy (Novelty 3).
"""

from __future__ import annotations

from .types import LifecycleStage


class LifecycleEstimator:
    def __init__(self, rated_life_cycles: int):
        self.rated_life_cycles = rated_life_cycles

    def stage(self, cumulative_cycles: int) -> tuple[LifecycleStage, float]:
        """Return (discrete stage, continuous progress in [0,1])."""
        progress = min(1.0, cumulative_cycles / self.rated_life_cycles)
        if progress < 0.2:
            return LifecycleStage.EARLY, progress
        if progress < 0.7:
            return LifecycleStage.MID, progress
        return LifecycleStage.LATE, progress

    @staticmethod
    def correction_gain(progress: float) -> float:
        """Scale factor applied to correction magnitude: conservative (0.4x)
        for a brand-new asset, assertive (1.6x) for one nearing end of life.
        A modest residual on a young asset is more plausibly sensor noise or
        run-in variation; the same residual late in life more plausibly
        reflects genuine accumulated wear."""
        return 0.4 + 1.2 * progress
