import { useEffect, useRef, useState } from "react";
import { api } from "../api";
import type { LedgerEntry, StepResponse, SummaryResponse } from "../api";
import { StatTile } from "../components/StatTile";
import { TrajectoryChart, type TrajectoryPoint } from "../components/TrajectoryChart";
import { LedgerTable } from "../components/LedgerTable";
import { BanditPanel } from "../components/BanditPanel";
import { driftTypeBadge, outcomeBadge } from "../components/Badge";

const TOTAL_STEPS = 400;

export function LiveView() {
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [points, setPoints] = useState<TrajectoryPoint[]>([]);
  const [lastStep, setLastStep] = useState<StepResponse | null>(null);
  const [summary, setSummary] = useState<SummaryResponse | null>(null);
  const [ledger, setLedger] = useState<LedgerEntry[]>([]);
  const [playing, setPlaying] = useState(false);
  const [done, setDone] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const playRef = useRef(false);

  const startSession = async () => {
    setError(null);
    try {
      const info = await api.createSession({
        rated_life_cycles: TOTAL_STEPS,
        seed: 42,
      });
      setSessionId(info.session_id);
      setPoints([]);
      setLastStep(null);
      setSummary(null);
      setLedger([]);
      setDone(false);
    } catch (e) {
      setError(String(e));
    }
  };

  useEffect(() => {
    startSession();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const refreshAux = async (sid: string) => {
    const [s, l] = await Promise.all([api.summary(sid), api.ledger(sid)]);
    setSummary(s);
    setLedger(l);
  };

  const doStep = async (n: number) => {
    if (!sessionId || done) return;
    try {
      const result = await api.step(sessionId, n);
      setLastStep(result);
      setPoints((prev) => [
        ...prev,
        {
          cycle: result.cycle,
          true_value: result.true_value,
          sensor_value: result.sensor_value,
          twin_prediction: result.twin_parameter_after,
        },
      ]);
      if (result.done) {
        setDone(true);
        setPlaying(false);
        playRef.current = false;
      }
      await refreshAux(sessionId);
    } catch (e) {
      setError(String(e));
      setPlaying(false);
      playRef.current = false;
    }
  };

  const togglePlay = () => {
    const next = !playing;
    setPlaying(next);
    playRef.current = next;
    if (next) runLoop();
  };

  const runLoop = async () => {
    while (playRef.current) {
      await doStep(1);
      await new Promise((r) => setTimeout(r, 60));
      if (!playRef.current) break;
    }
  };

  const reset = async () => {
    playRef.current = false;
    setPlaying(false);
    if (sessionId) await api.deleteSession(sessionId).catch(() => {});
    await startSession();
  };

  const progressPct = summary ? Math.round((summary.cycle / TOTAL_STEPS) * 100) : 0;

  return (
    <div>
      {error && (
        <div className="card" style={{ borderColor: "var(--critical)", marginBottom: 16 }}>
          <p style={{ color: "var(--critical)", margin: 0, fontSize: 13 }}>
            {error}. Is the backend running at http://127.0.0.1:8000?
          </p>
        </div>
      )}

      <div className="card">
        <div className="controls-row">
          <button className="primary" onClick={() => doStep(1)} disabled={!sessionId || done}>
            Step
          </button>
          <button className="primary" onClick={() => doStep(10)} disabled={!sessionId || done}>
            Step ×10
          </button>
          <button className="secondary" onClick={togglePlay} disabled={!sessionId || done}>
            {playing ? "Pause" : "Play"}
          </button>
          <button className="secondary" onClick={reset}>
            Reset session
          </button>
          <span style={{ color: "var(--text-secondary)", fontSize: 12, marginLeft: "auto" }}>
            Cycle {summary?.cycle ?? 0} / {TOTAL_STEPS} ({progressPct}%){done ? " — run complete" : ""}
          </span>
        </div>
      </div>

      <div className="grid-4" style={{ marginTop: 16 }}>
        <StatTile
          label="Twin parameter"
          value={summary ? summary.twin_parameter.toFixed(3) : "—"}
        />
        <StatTile
          label="Committed corrections"
          value={summary ? String(summary.committed_count) : "—"}
        />
        <StatTile label="Confirmed retrains" value={summary ? String(summary.retrain_count) : "—"} />
        <StatTile
          label="Autonomous reverts"
          value={summary ? String(summary.revert_count) : "—"}
          sub="Self-verify watchdog (§120)"
        />
      </div>

      <div className="card" style={{ marginTop: 16 }}>
        <p className="card-title">Twin tracking (live)</p>
        <TrajectoryChart data={points} />
      </div>

      {lastStep && (
        <div className="card" style={{ marginTop: 16 }}>
          <p className="card-title">Current cycle decision</p>
          <div className="grid-4">
            <div>
              <p className="stat-label">Drift classification</p>
              {driftTypeBadge(lastStep.drift_type)}
              <p className="stat-sub">confidence {lastStep.confidence.toFixed(2)}</p>
            </div>
            <div>
              <p className="stat-label">Lifecycle stage</p>
              <p style={{ margin: 0, fontSize: 14 }}>{lastStep.lifecycle_stage}</p>
              <p className="stat-sub">progress {(lastStep.lifecycle_progress * 100).toFixed(0)}%</p>
            </div>
            <div>
              <p className="stat-label">Strategy selected</p>
              <p style={{ margin: 0, fontSize: 14 }}>{lastStep.strategy.replace("_", " ")}</p>
              <p className="stat-sub">&Delta; {lastStep.delta_applied.toFixed(3)}</p>
            </div>
            <div>
              <p className="stat-label">Verification this cycle</p>
              {lastStep.verification ? (
                outcomeBadge(lastStep.verification.confirmed ? "confirmed" : "reverted")
              ) : (
                <span style={{ color: "var(--text-muted)", fontSize: 13 }}>none pending</span>
              )}
            </div>
          </div>
        </div>
      )}

      <div className="grid-2" style={{ marginTop: 16, alignItems: "start" }}>
        <div className="card">
          <p className="card-title">Contextual bandit value estimates (§116)</p>
          {summary && <BanditPanel banditValues={summary.bandit_values} />}
        </div>
        <div className="card">
          <p className="card-title">Provenance & audit ledger (§122)</p>
          <LedgerTable entries={ledger} />
        </div>
      </div>
    </div>
  );
}
