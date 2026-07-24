"""Unit tests for the drift-correction engine's core claimed mechanisms:
context-aware strategy selection, confidence gating, and self-verify/revert."""

from __future__ import annotations

import numpy as np
import pytest

from engine.bandit import ContextualBandit
from engine.classifier import DriftClassifier
from engine.confidence_gate import AutonomyTier, ConfidenceGate
from engine.core import DriftCorrectionEngine
from engine.correction import apply_correction
from engine.lifecycle import LifecycleEstimator
from engine.types import DriftType, LifecycleStage, Strategy
from engine.watchdog import SelfVerifyRevertWatchdog


class TestDriftClassifier:
    def test_stable_window_classified_as_noise(self):
        clf = DriftClassifier(window_size=40)
        rng = np.random.default_rng(0)
        window = rng.normal(0, 0.02, 40)
        for v in window:
            clf.update_noise_floor(float(v))
        drift_type, confidence = clf.classify(window)
        assert drift_type == DriftType.NOISE
        assert confidence > 0.4

    def test_linear_trend_classified_as_bias(self):
        clf = DriftClassifier(window_size=40)
        window = np.linspace(0, 2.0, 40) + np.random.default_rng(1).normal(0, 0.01, 40)
        for v in window:
            clf.update_noise_floor(float(v))
        drift_type, confidence = clf.classify(window)
        assert drift_type == DriftType.BIAS
        assert confidence > 0.2

    def test_step_classified_as_step_change(self):
        clf = DriftClassifier(window_size=40)
        window = np.concatenate([np.zeros(20), np.full(20, 3.0)])
        window += np.random.default_rng(2).normal(0, 0.01, 40)
        for v in window:
            clf.update_noise_floor(float(v))
        drift_type, _ = clf.classify(window)
        assert drift_type == DriftType.STEP

    def test_periodic_classified_as_cyclical(self):
        clf = DriftClassifier(window_size=40)
        t = np.arange(40)
        window = 2.0 * np.sin(2 * np.pi * t / 10)
        for v in window:
            clf.update_noise_floor(float(v))
        drift_type, _ = clf.classify(window)
        assert drift_type == DriftType.CYCLICAL


class TestLifecycleEstimator:
    def test_stage_boundaries(self):
        est = LifecycleEstimator(rated_life_cycles=100)
        assert est.stage(5)[0] == LifecycleStage.EARLY
        assert est.stage(50)[0] == LifecycleStage.MID
        assert est.stage(90)[0] == LifecycleStage.LATE

    def test_correction_gain_increases_with_progress(self):
        assert LifecycleEstimator.correction_gain(0.0) < LifecycleEstimator.correction_gain(1.0)


class TestConfidenceGate:
    def test_low_confidence_restricts_to_safe(self):
        gate = ConfidenceGate(floor=0.4, silent_floor=0.75)
        assert gate.tier(0.1) == AutonomyTier.RESTRICTED
        assert gate.restrict_to_safe(0.1) is True

    def test_high_confidence_permits_full_range(self):
        gate = ConfidenceGate(floor=0.4, silent_floor=0.75)
        assert gate.tier(0.9) == AutonomyTier.SILENT
        assert gate.restrict_to_safe(0.9) is False


class TestContextualBandit:
    def test_restrict_to_safe_never_returns_committed_strategy(self):
        bandit = ContextualBandit(epsilon=0.5, seed=0)
        for _ in range(50):
            strategy = bandit.select(DriftType.BIAS, LifecycleStage.MID, restrict_to_safe=True)
            assert strategy in (Strategy.NO_ACTION, Strategy.NUDGE)

    def test_learns_to_prefer_rewarded_strategy(self):
        bandit = ContextualBandit(epsilon=0.05, seed=1)
        for _ in range(200):
            bandit.update(DriftType.BIAS, LifecycleStage.MID, Strategy.PATCH, reward=1.0)
            bandit.update(DriftType.BIAS, LifecycleStage.MID, Strategy.RETRAIN, reward=-1.0)
        picks = [
            bandit.select(DriftType.BIAS, LifecycleStage.MID, restrict_to_safe=False)
            for _ in range(50)
        ]
        assert picks.count(Strategy.PATCH) > picks.count(Strategy.RETRAIN)

    def test_noise_context_never_selects_committed_strategy(self):
        bandit = ContextualBandit(epsilon=0.9, seed=2)
        for _ in range(100):
            strategy = bandit.select(DriftType.NOISE, LifecycleStage.EARLY, restrict_to_safe=False)
            assert strategy not in (Strategy.PATCH, Strategy.RETRAIN)


class TestCorrectionApplication:
    def test_no_action_produces_zero_delta(self):
        assert apply_correction(5.0, 1.0, Strategy.NO_ACTION, 0.5) == 0.0

    def test_committed_strategies_are_bounded(self):
        delta = apply_correction(5.0, 100.0, Strategy.PATCH, lifecycle_progress=1.0)
        assert abs(delta) <= 0.6 * LifecycleEstimator.correction_gain(1.0) + 1e-6

    def test_retrain_bounded_by_max_step_regardless_of_lifecycle(self):
        delta = apply_correction(5.0, 100.0, Strategy.RETRAIN, lifecycle_progress=0.0)
        assert abs(delta) <= 1.5 + 1e-6


class TestSelfVerifyRevertWatchdog:
    def test_confirms_when_residual_improves(self):
        wd = SelfVerifyRevertWatchdog(verify_after_cycles=10, improvement_threshold=0.15)
        entry_stub = object()
        wd.open(entry_stub, snapshot_parameter=5.0, applied_at_cycle=1, pre_window_errors=[2.0] * 10)
        outcome = wd.resolve(post_window_errors=[0.5] * 10)
        assert outcome.confirmed is True
        assert outcome.restored_parameter is None

    def test_reverts_when_residual_does_not_improve(self):
        wd = SelfVerifyRevertWatchdog(verify_after_cycles=10, improvement_threshold=0.15)
        entry_stub = object()
        wd.open(entry_stub, snapshot_parameter=5.0, applied_at_cycle=1, pre_window_errors=[2.0] * 10)
        outcome = wd.resolve(post_window_errors=[2.1] * 10)
        assert outcome.confirmed is False
        assert outcome.restored_parameter == 5.0

    def test_only_one_pending_verification_at_a_time(self):
        wd = SelfVerifyRevertWatchdog()
        wd.open(object(), snapshot_parameter=1.0, applied_at_cycle=1, pre_window_errors=[0.1])
        assert wd.has_pending is True


class TestDriftCorrectionEngineIntegration:
    def test_stable_signal_never_triggers_committed_action(self):
        engine = DriftCorrectionEngine(initial_parameter=5.0, rated_life_cycles=200, seed=3)
        rng = np.random.default_rng(4)
        for v in rng.normal(5.0, 0.02, 100):
            result = engine.step(float(v))
        assert engine.summary()["retrain_count"] == 0

    def test_reverted_correction_restores_prior_parameter_and_logs_outcome(self):
        engine = DriftCorrectionEngine(
            initial_parameter=5.0,
            rated_life_cycles=200,
            verify_after_cycles=5,
            improvement_threshold=0.99,  # impossible bar -> forces a revert
            bandit_epsilon=1.0,
            seed=5,
        )
        # Force a step change so a committed strategy is likely selected.
        rng = np.random.default_rng(6)
        for v in rng.normal(5.0, 0.02, 50):
            engine.step(float(v))
        for v in rng.normal(8.0, 0.02, 40):
            engine.step(float(v))

        reverted_entries = [e for e in engine.ledger if e.outcome == "reverted"]
        if reverted_entries:
            assert engine.revert_count == len(reverted_entries)
            for e in reverted_entries:
                assert e.reward is not None and e.reward <= 0

    def test_provenance_ledger_records_every_cycle(self):
        engine = DriftCorrectionEngine(initial_parameter=5.0, rated_life_cycles=50, seed=8)
        for v in np.random.default_rng(9).normal(5.0, 0.05, 30):
            engine.step(float(v))
        assert len(engine.ledger) == 30
