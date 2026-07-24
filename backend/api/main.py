"""FastAPI service exposing the Drift-Correction Engine (QC IDF-B) for live
step-through demos and replay of the saved benchmark run.

Run with: uvicorn api.main:app --reload --port 8000
"""

from __future__ import annotations

import json
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from engine.types import Strategy

from . import sessions
from .schemas import (
    CreateSessionRequest,
    LedgerEntryResponse,
    SessionInfo,
    StepResponse,
    SummaryResponse,
)

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

app = FastAPI(
    title="Digital Twin Drift-Correction Engine API",
    description="Backend for QC IDF-B: context-aware autonomous drift correction with self-verify/revert.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/api/sessions", response_model=SessionInfo)
def create_session(req: CreateSessionRequest) -> SessionInfo:
    session = sessions.create_session(req)
    return SessionInfo(
        session_id=session.session_id,
        cycle=session.engine.cycle,
        total_steps=len(session.sensor_stream),
    )


@app.get("/api/sessions/{session_id}", response_model=SessionInfo)
def get_session_info(session_id: str) -> SessionInfo:
    session = sessions.get_session(session_id)
    if session is None:
        raise HTTPException(404, "session not found")
    return SessionInfo(
        session_id=session.session_id,
        cycle=session.engine.cycle,
        total_steps=len(session.sensor_stream),
    )


@app.post("/api/sessions/{session_id}/step", response_model=StepResponse)
def step(session_id: str, n: int = 1) -> StepResponse:
    """Advance the session by n cycles (default 1) and return the final cycle's result."""
    session = sessions.get_session(session_id)
    if session is None:
        raise HTTPException(404, "session not found")

    total = len(session.sensor_stream)
    if session.cursor >= total:
        raise HTTPException(400, "run already complete")

    result = None
    n = max(1, n)
    for _ in range(n):
        if session.cursor >= total:
            break
        sensor_value = session.sensor_stream[session.cursor]
        result = session.engine.step(sensor_value)
        session.cursor += 1

    if result is None:
        raise HTTPException(400, "run already complete")

    idx = result.cycle - 1
    return StepResponse(
        cycle=result.cycle,
        sensor_value=result.sensor_value,
        twin_prediction=result.twin_prediction,
        residual=result.residual,
        true_value=session.true_values[idx] if idx < len(session.true_values) else None,
        phase_label=session.phase_labels[idx] if idx < len(session.phase_labels) else None,
        drift_type=result.context.drift_type.value,
        confidence=result.context.confidence,
        lifecycle_stage=result.context.lifecycle_stage.value,
        lifecycle_progress=result.context.lifecycle_progress,
        strategy=result.strategy.value,
        delta_applied=result.delta_applied,
        twin_parameter_after=result.twin_parameter_after,
        committed=result.committed,
        verification=result.verification,
        done=session.cursor >= total,
    )


@app.get("/api/sessions/{session_id}/summary", response_model=SummaryResponse)
def summary(session_id: str) -> SummaryResponse:
    session = sessions.get_session(session_id)
    if session is None:
        raise HTTPException(404, "session not found")
    return SummaryResponse(**session.engine.summary())


@app.get("/api/sessions/{session_id}/ledger", response_model=list[LedgerEntryResponse])
def ledger(session_id: str) -> list[LedgerEntryResponse]:
    session = sessions.get_session(session_id)
    if session is None:
        raise HTTPException(404, "session not found")
    return [
        LedgerEntryResponse(
            cycle=e.cycle,
            drift_type=e.drift_type.value,
            confidence=e.confidence,
            lifecycle_stage=e.lifecycle_stage.value,
            strategy=e.strategy.value,
            parameter_before=e.parameter_before,
            parameter_delta=e.parameter_delta,
            committed=e.committed,
            outcome=e.outcome,
            verify_cycle=e.verify_cycle,
            pre_error=e.pre_error,
            post_error=e.post_error,
            reward=e.reward,
        )
        for e in session.engine.ledger
    ]


@app.delete("/api/sessions/{session_id}")
def delete_session(session_id: str) -> dict:
    sessions.delete_session(session_id)
    return {"status": "deleted"}


@app.get("/api/replay/benchmark")
def replay_benchmark() -> dict:
    """Serve the pre-computed benchmark run artifact (configs A-D) for the
    static replay/comparison view. Run `python -m engine.benchmark` first."""
    path = DATA_DIR / "benchmark_run.json"
    if not path.exists():
        raise HTTPException(
            404, "No benchmark artifact found. Run `python -m engine.benchmark` in backend/ first."
        )
    return json.loads(path.read_text())
