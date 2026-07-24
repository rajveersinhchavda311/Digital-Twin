# Novelty-to-code mapping

The user's brief singled out three novelties as the strongest / most
defensible claims. This document shows exactly where and how each is
realized in the codebase, so the implementation can be checked against the
claim language.

## Novelty 1 — Context-Aware Bandit Selector for Correction Strategy

**Claim**: which correction to run (retrain / Kalman-nudge / parameter patch)
is treated as a decision problem learned over time, using context (drift
type, confidence, lifecycle stage) to pick the fix most likely to work, and
updated based on whether past picks actually reduced future error.

**Code**: `backend/engine/bandit.py` — `ContextualBandit`.

- Context key: `(DriftType, LifecycleStage)` — `bandit.py:_context_key`.
  Confidence is not folded into the context key itself (the IDF's §112 design
  choice: "keep the decision context compact enough to be learned reliably
  within a realistic number of operating cycles") but instead conditions a
  *separate* gate (Novelty implicit in §114 — see below) that restricts which
  strategies are even eligible before the bandit ever sees the context.
- Reward design: `core.py::_apply_verification_outcome` computes
  `reward = clip(±(pre_error - post_error) / pre_error, -1, 1)` — i.e. the
  *fractional* residual-error improvement (or worsening) actually observed
  N cycles later by the watchdog, not a proxy. This reward is fed back via
  `bandit.update()`.
- Value estimates: `bandit.py::ContextualBandit._q` — an incremental
  running-average update (`bandit.py::update`), exposed to the frontend via
  `bandit.snapshot()` and rendered live in `BanditPanel.tsx`.
- Exploration: epsilon-greedy (`bandit.py::select`), matching the IDF's
  working prototype; `Alternative Embodiments` names LinUCB/Thompson
  sampling as substitutes for higher-cardinality context spaces — swapping
  the exploration policy only requires reimplementing `select`/`update`
  behind the same two-method interface.
- Verified in `tests/test_engine.py::TestContextualBandit` — confirms the
  bandit learns to prefer a strategy that was consistently rewarded over one
  that was consistently punished, in the same context.

## Novelty 2 — Autonomous Confidence-Gated Self-Verify-and-Revert

**Claim**: after applying a correction, the engine re-checks the residual N
cycles later and autonomously reverts itself if the fix didn't measurably
help, with no human clicking "undo."

**Code**: `backend/engine/watchdog.py` — `SelfVerifyRevertWatchdog`.

- **Snapshot before committing**: `core.py::step` — before a `patch` or
  `retrain` strategy is applied, `watchdog.open()` is called with the
  pre-correction parameter value and the pre-correction residual-error
  window. Only `patch`/`retrain` are "committed" (`types.py::COMMITTED_STRATEGIES`)
  — `no_action`/`nudge` are lightweight and don't trigger snapshotting.
- **No overlapping pending corrections**: `core.py::step` computes
  `restrict_to_safe = gate.restrict_to_safe(confidence) or watchdog.has_pending`
  — while a committed correction's outcome is still open, the bandit is
  denied access to `patch`/`retrain` regardless of what it would otherwise
  pick, so a second committed action can never corrupt the first's snapshot.
- **Autonomous re-check**: `watchdog.py::ready()` / `resolve()` — after
  `verify_after_cycles` further readings have accumulated, the pre- and
  post-correction mean-absolute residual error are compared. If improvement
  ≥ `improvement_threshold`, the correction is confirmed (snapshot
  discarded); otherwise `resolve()` returns `restored_parameter`, and
  `core.py::_apply_verification_outcome` writes it directly back into
  `self.twin_parameter` — **with no human call in that path**. This mirrors
  the IDF's explicit language: "without requiring a human operator to
  review, approve, or even be made aware of the reversal at the time it
  occurs."
- **Auditability**: every outcome (`confirmed`/`reverted`) is written into
  the same `ProvenanceEntry` that was opened at commit time
  (`core.py::_apply_verification_outcome` mutates `target.outcome`,
  `target.pre_error`, `target.post_error`, `target.reward`), so the ledger
  always shows the full lifecycle of a committed correction in one row.
- Verified in `tests/test_engine.py::TestSelfVerifyRevertWatchdog` (unit
  level — confirms/reverts correctly given synthetic pre/post windows) and
  `TestDriftCorrectionEngineIntegration::test_reverted_correction_restores_prior_parameter_and_logs_outcome`
  (integration level — an artificially impossible improvement threshold
  forces the engine to demonstrably restore its prior parameter within a
  live `step()` loop).
- Demonstrated live in the dashboard's **Live step-through** tab: the
  "current cycle decision" panel shows a `pending` badge the cycle a
  committed correction is applied, then `confirmed`/`reverted` the cycle its
  verification window resolves — see `frontend/src/views/LiveView.tsx`.

## Novelty 3 — Lifecycle-Stage-Aware Correction Philosophy

**Claim**: a young asset's drift is treated more conservatively (assumed
sensor noise) than an old asset's same-sized drift (assumed real wear); this
lifecycle signal also feeds Novelty 1 as context.

**Code**: `backend/engine/lifecycle.py` — `LifecycleEstimator`.

- **Stage discretization**: `LifecycleEstimator.stage()` buckets a
  continuous `cumulative_cycles / rated_life_cycles` progress signal into
  `early` (<20%), `mid` (20–70%), `late` (≥70%) — feeding the bandit's
  context key directly (Novelty 1's `LifecycleStage` component).
- **Correction aggressiveness scaling**: `LifecycleEstimator.correction_gain()`
  — a linear map from `progress ∈ [0,1]` to a gain in `[0.4, 1.6]`, applied
  in `correction.py::apply_correction` to scale how much of the observed
  residual a `nudge`/`patch` strategy tries to close in one step. A young
  asset's correction is therefore damped to 0.4x baseline aggressiveness; an
  asset nearing end-of-life is corrected up to 1.6x as aggressively for the
  *same* residual, matching the IDF's stated rationale that a modest
  residual is more plausibly noise/run-in variation early in life and more
  plausibly accumulated wear late in life.
- `retrain`'s absolute step bound (`MAX_STEP[Strategy.RETRAIN]`) is
  deliberately *not* lifecycle-scaled in `correction.py`, since it is
  already the most consequential strategy and the IDF's safety-limit
  language ("no single correction can move the twin's state further than a
  pre-set safety limit in one action") applies uniformly to it.
- Verified in `tests/test_engine.py::TestLifecycleEstimator` and
  `TestCorrectionApplication::test_committed_strategies_are_bounded`.
- Visible in the dashboard as the "Lifecycle stage" / "progress %" readout
  in `LiveView.tsx`'s current-cycle panel, and as the `lifecycle_stage`
  column in both the ledger table and the bandit context rows (e.g.
  `step_change · mid` vs `step_change · early` are tracked as distinct
  learning contexts).

## Honesty notes carried over from the IDF

Per the IDF's own Experimental Validation section, this reference
implementation reproduces (not just claims) two of its most important
caveats, both visible in the **Benchmark replay** tab:

1. The proposed engine is *not* uniformly better than a naive always-nudge
   baseline in every phase within a short run — it trades raw reaction
   speed for auditable, verification-gated safety. The per-phase MAE table
   shows this plainly rather than hiding it.
2. The bandit's value estimates are still forming over a single 1,000-cycle
   run; `n` counts shown in the bandit panel make clear how few observations
   back each (context, strategy) estimate, so the panel doesn't overstate
   confidence in an undertrained policy.
