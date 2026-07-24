"""Autonomous Self-Verification & Revert Watchdog (§120) — Novelty 2.

Before a committed correction (patch/retrain) is applied, records a snapshot
of the twin's pre-correction parameter state. After a predetermined number
of subsequent operating cycles, re-measures the residual error over that
window and compares it against the error observed over an equivalent window
immediately before the correction. If improved by at least a pre-committed
threshold, the correction is confirmed; otherwise the twin is autonomously
restored to the pre-correction snapshot — with no human review, selection,
or authorization involved at the time of the reversal.

Only one committed correction may be pending verification at a time: while
one is outstanding, the engine is restricted to non-committed actions so
overlapping self-modifications cannot corrupt the snapshot a later reversal
would depend on.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .types import ProvenanceEntry, Strategy


@dataclass
class PendingVerification:
    entry: ProvenanceEntry
    snapshot_parameter: float
    applied_at_cycle: int
    verify_at_cycle: int
    pre_window_errors: list[float]


@dataclass
class VerificationOutcome:
    confirmed: bool
    reward: float
    pre_error: float
    post_error: float
    restored_parameter: float | None = None


class SelfVerifyRevertWatchdog:
    def __init__(self, verify_after_cycles: int = 20, improvement_threshold: float = 0.15):
        self.verify_after_cycles = verify_after_cycles
        self.improvement_threshold = improvement_threshold
        self.pending: PendingVerification | None = None

    @property
    def has_pending(self) -> bool:
        return self.pending is not None

    def open(
        self,
        entry: ProvenanceEntry,
        snapshot_parameter: float,
        applied_at_cycle: int,
        pre_window_errors: list[float],
    ) -> None:
        self.pending = PendingVerification(
            entry=entry,
            snapshot_parameter=snapshot_parameter,
            applied_at_cycle=applied_at_cycle,
            verify_at_cycle=applied_at_cycle + self.verify_after_cycles,
            pre_window_errors=list(pre_window_errors),
        )

    def ready(self, current_cycle: int) -> bool:
        return self.pending is not None and current_cycle >= self.pending.verify_at_cycle

    def resolve(self, post_window_errors: list[float]) -> VerificationOutcome:
        """Compare pre/post windows and confirm or revert (steps 220-226)."""
        assert self.pending is not None
        pre_error = sum(abs(e) for e in self.pending.pre_window_errors) / max(
            1, len(self.pending.pre_window_errors)
        )
        post_error = sum(abs(e) for e in post_window_errors) / max(1, len(post_window_errors))

        improvement = (pre_error - post_error) / (pre_error + 1e-9)
        confirmed = improvement >= self.improvement_threshold

        if confirmed:
            reward = float(max(0.0, min(1.0, improvement)))
            outcome = VerificationOutcome(
                confirmed=True, reward=reward, pre_error=pre_error, post_error=post_error
            )
        else:
            reward = float(max(-1.0, min(0.0, improvement)))
            outcome = VerificationOutcome(
                confirmed=False,
                reward=reward,
                pre_error=pre_error,
                post_error=post_error,
                restored_parameter=self.pending.snapshot_parameter,
            )

        self.pending = None
        return outcome
