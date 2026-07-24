"""Pydantic response/request models for the API."""

from __future__ import annotations

from pydantic import BaseModel


class CreateSessionRequest(BaseModel):
    initial_parameter: float = 5.0
    rated_life_cycles: int = 1000
    confidence_floor: float = 0.4
    confidence_silent_floor: float = 0.75
    verify_after_cycles: int = 20
    improvement_threshold: float = 0.15
    bandit_epsilon: float = 0.15
    seed: int | None = None


class SessionInfo(BaseModel):
    session_id: str
    cycle: int
    total_steps: int


class StepResponse(BaseModel):
    cycle: int
    sensor_value: float
    twin_prediction: float
    residual: float
    true_value: float | None = None
    phase_label: str | None = None
    drift_type: str
    confidence: float
    lifecycle_stage: str
    lifecycle_progress: float
    strategy: str
    delta_applied: float
    twin_parameter_after: float
    committed: bool
    verification: dict | None = None
    done: bool = False


class BanditSnapshot(BaseModel):
    values: dict


class SummaryResponse(BaseModel):
    cycle: int
    twin_parameter: float
    retrain_count: int
    revert_count: int
    committed_count: int
    bandit_values: dict


class LedgerEntryResponse(BaseModel):
    cycle: int
    drift_type: str
    confidence: float
    lifecycle_stage: str
    strategy: str
    parameter_before: float
    parameter_delta: float
    committed: bool
    outcome: str
    verify_cycle: int | None = None
    pre_error: float | None = None
    post_error: float | None = None
    reward: float | None = None
