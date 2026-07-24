const BASE_URL = "http://127.0.0.1:8000";

export interface SessionInfo {
  session_id: string;
  cycle: number;
  total_steps: number;
}

export interface StepResponse {
  cycle: number;
  sensor_value: number;
  twin_prediction: number;
  residual: number;
  true_value: number | null;
  phase_label: string | null;
  drift_type: string;
  confidence: number;
  lifecycle_stage: string;
  lifecycle_progress: number;
  strategy: string;
  delta_applied: number;
  twin_parameter_after: number;
  committed: boolean;
  verification: {
    resolved_cycle: number;
    confirmed: boolean;
    pre_error: number;
    post_error: number;
    reward: number;
  } | null;
  done: boolean;
}

export interface SummaryResponse {
  cycle: number;
  twin_parameter: number;
  retrain_count: number;
  revert_count: number;
  committed_count: number;
  bandit_values: Record<string, Record<string, { q: number; n: number }>>;
}

export interface LedgerEntry {
  cycle: number;
  drift_type: string;
  confidence: number;
  lifecycle_stage: string;
  strategy: string;
  parameter_before: number;
  parameter_delta: number;
  committed: boolean;
  outcome: string;
  verify_cycle: number | null;
  pre_error: number | null;
  post_error: number | null;
  reward: number | null;
}

export interface BenchmarkArtifact {
  true_value: number[];
  sensor_value: number[];
  phase_labels: string[];
  trajectories: Record<string, number[]>;
  results: Record<
    string,
    { mae: Record<string, number>; reverts: number; retrains: number }
  >;
  engine_cycle_log: StepResponse[];
  engine_summary: SummaryResponse;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE_URL}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (!res.ok) {
    const text = await res.text().catch(() => res.statusText);
    throw new Error(`${res.status} ${text}`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  health: () => request<{ status: string }>("/api/health"),

  createSession: (params: {
    initial_parameter?: number;
    rated_life_cycles?: number;
    confidence_floor?: number;
    confidence_silent_floor?: number;
    verify_after_cycles?: number;
    improvement_threshold?: number;
    bandit_epsilon?: number;
    seed?: number;
  }) =>
    request<SessionInfo>("/api/sessions", {
      method: "POST",
      body: JSON.stringify(params),
    }),

  step: (sessionId: string, n = 1) =>
    request<StepResponse>(`/api/sessions/${sessionId}/step?n=${n}`, {
      method: "POST",
    }),

  summary: (sessionId: string) =>
    request<SummaryResponse>(`/api/sessions/${sessionId}/summary`),

  ledger: (sessionId: string) =>
    request<LedgerEntry[]>(`/api/sessions/${sessionId}/ledger`),

  deleteSession: (sessionId: string) =>
    request<{ status: string }>(`/api/sessions/${sessionId}`, {
      method: "DELETE",
    }),

  replayBenchmark: () =>
    request<BenchmarkArtifact>("/api/replay/benchmark"),
};
