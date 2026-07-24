import { useEffect, useMemo, useState } from "react";
import { api } from "../api";
import type { BenchmarkArtifact, LedgerEntry } from "../api";
import { StatTile } from "../components/StatTile";
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { LedgerTable } from "../components/LedgerTable";
import { BanditPanel } from "../components/BanditPanel";

const CONFIG_COLORS: Record<string, string> = {
  "A: No Correction": "var(--text-muted)",
  "B: Always Full Retrain": "var(--series-6)",
  "C: Always Incremental": "var(--series-7)",
  "D: Proposed Engine": "var(--series-2)",
};

const PHASE_LABELS: Record<string, string> = {
  stable: "Stable",
  bias_drift: "Bias drift",
  step_change: "Step change",
  cyclical: "Cyclical",
  noisy_sensor: "Noisy sensor",
};

export function ReplayView() {
  const [artifact, setArtifact] = useState<BenchmarkArtifact | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .replayBenchmark()
      .then(setArtifact)
      .catch((e) => setError(String(e)));
  }, []);

  const chartData = useMemo(() => {
    if (!artifact) return [];
    return artifact.true_value.map((tv, i) => ({
      cycle: i,
      "True asset value": tv,
      "Raw sensor reading": artifact.sensor_value[i],
      "A: No Correction": artifact.trajectories["A: No Correction"][i],
      "B: Always Full Retrain": artifact.trajectories["B: Always Full Retrain"][i],
      "C: Always Incremental": artifact.trajectories["C: Always Incremental"][i],
      "D: Proposed Engine": artifact.trajectories["D: Proposed Engine"][i],
    }));
  }, [artifact]);

  const phaseBoundaries = useMemo(() => {
    if (!artifact) return [];
    const bounds: number[] = [];
    let prev = artifact.phase_labels[0];
    artifact.phase_labels.forEach((label, i) => {
      if (label !== prev) {
        bounds.push(i);
        prev = label;
      }
    });
    return bounds;
  }, [artifact]);

  const ledgerFromLog: LedgerEntry[] = useMemo(() => {
    if (!artifact) return [];
    return artifact.engine_cycle_log
      .filter((c) => c.committed)
      .map((c) => ({
        cycle: c.cycle,
        drift_type: c.drift_type,
        confidence: c.confidence,
        lifecycle_stage: c.lifecycle_stage,
        strategy: c.strategy,
        parameter_before: c.twin_parameter_after - c.delta_applied,
        parameter_delta: c.delta_applied,
        committed: c.committed,
        outcome: c.verification ? (c.verification.confirmed ? "confirmed" : "reverted") : "pending",
        verify_cycle: c.verification?.resolved_cycle ?? null,
        pre_error: c.verification?.pre_error ?? null,
        post_error: c.verification?.post_error ?? null,
        reward: c.verification?.reward ?? null,
      }));
  }, [artifact]);

  if (error) {
    return (
      <div className="card">
        <p style={{ color: "var(--critical)", fontSize: 13, margin: 0 }}>
          {error}. Run <code>python -m engine.benchmark</code> in backend/ and ensure the API server is
          running.
        </p>
      </div>
    );
  }

  if (!artifact) {
    return <div className="empty-state">Loading benchmark replay…</div>;
  }

  const d = artifact.results["D: Proposed Engine"];

  return (
    <div>
      <div className="grid-4">
        <StatTile label="Overall MAE — Proposed Engine" value={d.mae.overall.toFixed(3)} />
        <StatTile
          label="Overall MAE — No Correction"
          value={artifact.results["A: No Correction"].mae.overall.toFixed(3)}
        />
        <StatTile label="Autonomous reverts" value={String(d.reverts)} sub="Self-verify watchdog (§120)" />
        <StatTile label="Confirmed retrains" value={String(d.retrains)} />
      </div>

      <div className="card" style={{ marginTop: 16 }}>
        <p className="card-title">
          Digital twin parameter tracking under injected drift (5-phase synthetic benchmark)
        </p>
        <ResponsiveContainer width="100%" height={360}>
          <LineChart data={chartData} margin={{ top: 8, right: 16, left: 0, bottom: 0 }}>
            <CartesianGrid stroke="var(--gridline)" vertical={false} />
            <XAxis dataKey="cycle" stroke="var(--baseline)" tick={{ fill: "var(--text-muted)", fontSize: 11 }} />
            <YAxis stroke="var(--baseline)" tick={{ fill: "var(--text-muted)", fontSize: 11 }} width={40} />
            <Tooltip
              contentStyle={{
                background: "var(--surface-1)",
                border: "1px solid var(--border)",
                borderRadius: 8,
                fontSize: 12,
              }}
            />
            <Legend wrapperStyle={{ fontSize: 11 }} />
            {phaseBoundaries.map((x) => (
              <ReferenceLine key={x} x={x} stroke="var(--gridline)" strokeDasharray="3 3" />
            ))}
            <Line type="monotone" dataKey="Raw sensor reading" stroke="var(--series-3)" strokeWidth={0.75} dot={false} isAnimationActive={false} />
            <Line type="monotone" dataKey="True asset value" stroke="var(--text-primary)" strokeWidth={1.5} strokeDasharray="4 3" dot={false} isAnimationActive={false} />
            <Line type="monotone" dataKey="A: No Correction" stroke={CONFIG_COLORS["A: No Correction"]} strokeWidth={1} dot={false} isAnimationActive={false} />
            <Line type="monotone" dataKey="B: Always Full Retrain" stroke={CONFIG_COLORS["B: Always Full Retrain"]} strokeWidth={1} dot={false} isAnimationActive={false} />
            <Line type="monotone" dataKey="C: Always Incremental" stroke={CONFIG_COLORS["C: Always Incremental"]} strokeWidth={1} dot={false} isAnimationActive={false} />
            <Line type="monotone" dataKey="D: Proposed Engine" stroke={CONFIG_COLORS["D: Proposed Engine"]} strokeWidth={2} dot={false} isAnimationActive={false} />
          </LineChart>
        </ResponsiveContainer>
      </div>

      <div className="card" style={{ marginTop: 16 }}>
        <p className="card-title">Mean absolute tracking error by phase</p>
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th>Configuration</th>
                {Object.keys(PHASE_LABELS).map((p) => (
                  <th key={p}>{PHASE_LABELS[p]}</th>
                ))}
                <th>Overall</th>
                <th>Reverts</th>
                <th>Retrains</th>
              </tr>
            </thead>
            <tbody>
              {Object.entries(artifact.results).map(([label, r]) => (
                <tr key={label}>
                  <td style={{ color: CONFIG_COLORS[label] }}>{label}</td>
                  {Object.keys(PHASE_LABELS).map((p) => (
                    <td key={p}>{r.mae[p]?.toFixed(3) ?? "—"}</td>
                  ))}
                  <td style={{ fontWeight: 600 }}>{r.mae.overall.toFixed(3)}</td>
                  <td>{r.reverts}</td>
                  <td>{r.retrains}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="grid-2" style={{ marginTop: 16, alignItems: "start" }}>
        <div className="card">
          <p className="card-title">Learned bandit value estimates (§116) — end of run</p>
          <BanditPanel banditValues={artifact.engine_summary.bandit_values} />
        </div>
        <div className="card">
          <p className="card-title">Committed corrections & self-verification outcomes (§120, §122)</p>
          <LedgerTable entries={ledgerFromLog} emptyLabel="No committed corrections were applied in this run." />
        </div>
      </div>
    </div>
  );
}
