"""In-memory session store for live step-through demo runs.

A "session" pairs a DriftCorrectionEngine instance with a pre-generated
synthetic sensor stream (§102 stands in for a live sensor feed here), so the
frontend can step, play, or pause through a full 5-phase run while watching
the engine's live decisions."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field

from engine.core import DriftCorrectionEngine
from engine.synthetic import generate_benchmark

from .schemas import CreateSessionRequest


@dataclass
class Session:
    session_id: str
    engine: DriftCorrectionEngine
    sensor_stream: list[float]
    true_values: list[float]
    phase_labels: list[str]
    cursor: int = 0


_SESSIONS: dict[str, Session] = {}


def create_session(req: CreateSessionRequest) -> Session:
    run = generate_benchmark(total_steps=req.rated_life_cycles, seed=req.seed or 42)
    engine = DriftCorrectionEngine(
        initial_parameter=req.initial_parameter,
        rated_life_cycles=req.rated_life_cycles,
        confidence_floor=req.confidence_floor,
        confidence_silent_floor=req.confidence_silent_floor,
        verify_after_cycles=req.verify_after_cycles,
        improvement_threshold=req.improvement_threshold,
        bandit_epsilon=req.bandit_epsilon,
        seed=req.seed,
    )
    session_id = str(uuid.uuid4())
    session = Session(
        session_id=session_id,
        engine=engine,
        sensor_stream=run.sensor_value.tolist(),
        true_values=run.true_value.tolist(),
        phase_labels=run.phase_labels,
    )
    _SESSIONS[session_id] = session
    return session


def get_session(session_id: str) -> Session | None:
    return _SESSIONS.get(session_id)


def delete_session(session_id: str) -> None:
    _SESSIONS.pop(session_id, None)
