# Architecture

This document maps the IDF's numbered reference elements (FIG. 1 / FIG. 2 in
`QC IDF-B.pdf`) onto the actual code in `backend/engine/`.

## Module map

| IDF ref. | Element | Module |
|---|---|---|
| 100 | Physical Asset / Process | External — represented by the synthetic benchmark or a live sensor feed |
| 102 | Sensor Interface & Synchronization Layer | `api/sessions.py` (feeds readings into the engine one cycle at a time) |
| 104 | Digital Twin Model | `DriftCorrectionEngine.twin_parameter` in `engine/core.py` — a scalar stand-in for an arbitrary twin's internal state |
| 106 | Residual Computation Unit | `DriftCorrectionEngine.step()` — `residual = sensor_value - twin_prediction` |
| 108 | Drift-Type Classifier | `engine/classifier.py` — `DriftClassifier` |
| 110 | Lifecycle-Stage Estimator | `engine/lifecycle.py` — `LifecycleEstimator` |
| 112 | Context Vector Construction | `engine/types.py` — `ContextVector`, assembled in `core.py` |
| 114 | Confidence-Gated Autonomy Tier Selector | `engine/confidence_gate.py` — `ConfidenceGate` |
| 116 | Contextual Strategy-Selection Module | `engine/bandit.py` — `ContextualBandit` |
| 118 | Correction Application Module | `engine/correction.py` — `apply_correction()` |
| 120 | Autonomous Self-Verification & Revert Watchdog | `engine/watchdog.py` — `SelfVerifyRevertWatchdog` |
| 122 | Provenance & Audit Ledger | `engine/types.py` — `ProvenanceEntry`; accumulated as `DriftCorrectionEngine.ledger` |

`engine/core.py`'s `DriftCorrectionEngine.step()` is the FIG. 2 method flow —
each call runs one full pass: acquire reading → compute residual → classify
drift → estimate lifecycle stage → build context → confidence-gate → bandit
select → apply correction → (if committed) snapshot for verification →
resolve any verification whose window has elapsed → log to ledger.

## Repository layout

```
backend/
  engine/
    types.py          Shared enums/dataclasses (DriftType, Strategy, ContextVector, ProvenanceEntry)
    classifier.py      §108 Drift-Type Classifier
    lifecycle.py        §110 Lifecycle-Stage Estimator
    confidence_gate.py  §114 Confidence-Gated Autonomy Tier Selector
    bandit.py            §116 Contextual Strategy-Selection Module (Novelty 1)
    correction.py         §118 Correction Application Module
    watchdog.py            §120 Self-Verification & Revert Watchdog (Novelty 2)
    core.py                  Orchestrating engine (FIG. 2 loop) + §122 ledger
    synthetic.py              5-phase synthetic benchmark generator
    baselines.py               Naive configs A/B/C for comparison
    benchmark.py                 Runs A-D, prints table, saves chart + JSON artifact
  api/
    main.py              FastAPI routes
    sessions.py            In-memory session store for live step-through
    schemas.py               Pydantic request/response models
  tests/
    test_engine.py         Unit tests for every claimed mechanism
  data/                       Saved benchmark artifacts (generated, not hand-written)
frontend/
  src/
    api.ts                  Typed fetch client
    theme.css                  Design tokens (light/dark)
    components/                  StatTile, Badge, TrajectoryChart, LedgerTable, BanditPanel
    views/
      LiveView.tsx              Step-through demo against a live session
      ReplayView.tsx              Loads the saved A/B/C/D benchmark run
    App.tsx                        Tab shell
```

## Why a scalar twin parameter

The IDF is explicit that the invention is a *supervisory layer* agnostic to
the twin's internal construction (physics-based, data-driven, or hybrid) —
it operates on "the twin's parameters and its predictions," not on any
particular twin-construction technique. The reference implementation
therefore represents the twin as a single scalar parameter being tracked
against a single sensor channel, exactly mirroring the IDF's own
Experimental Validation section (a scalar "true asset parameter" tracked
against a single sensor). Extending to a vector-valued twin means running
one classifier/context/correction pipeline per monitored channel — the
per-cycle orchestration in `core.py` is unchanged.

## Design choices not fully specified by the IDF

The IDF states its own classifier's internal method, bandit algorithm, and
specific correction strategies are illustrative, not claimed as novel — "what
the invention adds is what happens *next* with its output." Where the IDF
leaves an implementation detail open, this codebase makes a concrete choice
and documents it in the relevant module's docstring:

- **Classifier**: statistical tests (linear-trend significance, change-point
  search, periodogram-based periodicity) rather than a trained neural
  classifier — matches the IDF's own working prototype.
- **Bandit**: tabular epsilon-greedy over `(drift_type, lifecycle_stage)` →
  `strategy`, rather than LinUCB/Thompson sampling/a neural bandit — again
  matches the IDF's working prototype; the Alternative Embodiments section
  names these as substitutable.
- **Verification test**: fixed-window before/after mean-absolute-error
  comparison against a relative improvement threshold, rather than a
  sequential probability ratio test.
