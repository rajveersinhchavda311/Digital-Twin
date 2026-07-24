import type { LedgerEntry } from "../api";
import { driftTypeBadge, outcomeBadge } from "./Badge";

interface Props {
  entries: LedgerEntry[];
  emptyLabel?: string;
}

export function LedgerTable({ entries, emptyLabel }: Props) {
  if (entries.length === 0) {
    return <div className="empty-state">{emptyLabel ?? "No provenance entries yet."}</div>;
  }

  const reversed = [...entries].reverse();

  return (
    <div className="table-scroll">
      <table>
        <thead>
          <tr>
            <th>Cycle</th>
            <th>Drift type</th>
            <th>Confidence</th>
            <th>Lifecycle</th>
            <th>Strategy</th>
            <th>&Delta; applied</th>
            <th>Committed</th>
            <th>Outcome</th>
            <th>Reward</th>
          </tr>
        </thead>
        <tbody>
          {reversed.map((e) => (
            <tr key={e.cycle}>
              <td>{e.cycle}</td>
              <td>{driftTypeBadge(e.drift_type)}</td>
              <td>{e.confidence.toFixed(2)}</td>
              <td>{e.lifecycle_stage}</td>
              <td>{e.strategy.replace("_", " ")}</td>
              <td>{e.parameter_delta.toFixed(3)}</td>
              <td>{e.committed ? "yes" : "no"}</td>
              <td>{outcomeBadge(e.outcome)}</td>
              <td>{e.reward !== null ? e.reward.toFixed(2) : "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
