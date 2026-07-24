# API Reference

Base URL: `http://127.0.0.1:8000`

Interactive OpenAPI docs are also served at `/docs` (Swagger UI) and
`/redoc` while the server is running.

## `GET /api/health`

Health check. Returns `{"status": "ok"}`.

## `POST /api/sessions`

Creates a new engine session backed by a freshly generated 5-phase synthetic
sensor stream (§102 stand-in). Returns immediately at cycle 0 — call `/step`
to advance it.

Body (all fields optional, defaults shown):

```json
{
  "initial_parameter": 5.0,
  "rated_life_cycles": 1000,
  "confidence_floor": 0.4,
  "confidence_silent_floor": 0.75,
  "verify_after_cycles": 20,
  "improvement_threshold": 0.15,
  "bandit_epsilon": 0.15,
  "seed": null
}
```

Response: `{"session_id": "...", "cycle": 0, "total_steps": 1000}`

## `GET /api/sessions/{session_id}`

Returns the session's current cycle and total step count.

## `POST /api/sessions/{session_id}/step?n=1`

Advances the session by `n` cycles (default 1) and returns the result of the
**final** cycle stepped — including the drift classification, confidence,
lifecycle stage, selected strategy, applied delta, and (if a pending
committed correction's verification window elapsed on this cycle) the
verification outcome. `done: true` once the synthetic stream is exhausted.

## `GET /api/sessions/{session_id}/summary`

Returns cumulative session state: current twin parameter, retrain count,
revert count, committed-action count, and the full learned bandit
value-estimate table (`bandit_values`, keyed `"{drift_type}|{lifecycle_stage}"`).

## `GET /api/sessions/{session_id}/ledger`

Returns the full provenance ledger (§122) as a list, one entry per cycle,
oldest first.

## `DELETE /api/sessions/{session_id}`

Discards a session's in-memory state.

## `GET /api/replay/benchmark`

Serves the pre-computed benchmark artifact written by
`python -m engine.benchmark` (`backend/data/benchmark_run.json`) — the full
comparison of configs A (no correction) / B (always full retrain) / C
(always incremental) / D (proposed engine) across the IDF's 5-phase
synthetic benchmark, including per-phase MAE, the complete engine cycle log,
and the final bandit value-estimate snapshot. Returns 404 with an
instructive message if the artifact hasn't been generated yet.
