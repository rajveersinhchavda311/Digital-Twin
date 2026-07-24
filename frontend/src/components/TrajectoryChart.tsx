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

export interface TrajectoryPoint {
  cycle: number;
  true_value?: number | null;
  sensor_value?: number | null;
  twin_prediction?: number | null;
  reverted?: boolean;
}

interface Props {
  data: TrajectoryPoint[];
  phaseBoundaries?: number[];
  height?: number;
}

export function TrajectoryChart({ data, phaseBoundaries, height = 320 }: Props) {
  return (
    <ResponsiveContainer width="100%" height={height}>
      <LineChart data={data} margin={{ top: 8, right: 16, left: 0, bottom: 0 }}>
        <CartesianGrid stroke="var(--gridline)" vertical={false} />
        <XAxis
          dataKey="cycle"
          stroke="var(--baseline)"
          tick={{ fill: "var(--text-muted)", fontSize: 11 }}
        />
        <YAxis
          stroke="var(--baseline)"
          tick={{ fill: "var(--text-muted)", fontSize: 11 }}
          width={40}
        />
        <Tooltip
          contentStyle={{
            background: "var(--surface-1)",
            border: "1px solid var(--border)",
            borderRadius: 8,
            fontSize: 12,
          }}
          labelStyle={{ color: "var(--text-primary)" }}
        />
        <Legend wrapperStyle={{ fontSize: 12 }} />
        {phaseBoundaries?.map((x) => (
          <ReferenceLine key={x} x={x} stroke="var(--gridline)" strokeDasharray="3 3" />
        ))}
        <Line
          type="monotone"
          dataKey="sensor_value"
          name="Sensor reading"
          stroke="var(--series-3)"
          strokeWidth={1}
          dot={false}
          isAnimationActive={false}
        />
        <Line
          type="monotone"
          dataKey="true_value"
          name="True asset value"
          stroke="var(--text-muted)"
          strokeWidth={1.5}
          strokeDasharray="4 3"
          dot={false}
          isAnimationActive={false}
        />
        <Line
          type="monotone"
          dataKey="twin_prediction"
          name="Twin prediction"
          stroke="var(--series-1)"
          strokeWidth={2}
          dot={false}
          isAnimationActive={false}
        />
      </LineChart>
    </ResponsiveContainer>
  );
}
