import type { SummaryResponse } from "../api";

interface Props {
  banditValues: SummaryResponse["bandit_values"];
}

const STRATEGY_ORDER = ["no_action", "nudge", "patch", "retrain"];

export function BanditPanel({ banditValues }: Props) {
  const contexts = Object.keys(banditValues).sort();

  if (contexts.length === 0) {
    return <div className="empty-state">No context/strategy value estimates learned yet.</div>;
  }

  return (
    <div className="table-scroll">
      <table>
        <thead>
          <tr>
            <th>Context (drift × lifecycle)</th>
            {STRATEGY_ORDER.map((s) => (
              <th key={s}>{s.replace("_", " ")}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {contexts.map((ctx) => {
            const values = banditValues[ctx];
            const best = STRATEGY_ORDER.reduce((a, b) =>
              (values[b]?.q ?? -Infinity) > (values[a]?.q ?? -Infinity) ? b : a
            );
            return (
              <tr key={ctx}>
                <td>{ctx.replace("|", " · ")}</td>
                {STRATEGY_ORDER.map((s) => {
                  const v = values[s];
                  const isBest = s === best && (v?.n ?? 0) > 0;
                  return (
                    <td
                      key={s}
                      style={{
                        fontWeight: isBest ? 600 : 400,
                        color: isBest ? "var(--series-1)" : undefined,
                      }}
                    >
                      {v ? `${v.q.toFixed(2)} (n=${v.n})` : "—"}
                    </td>
                  );
                })}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
