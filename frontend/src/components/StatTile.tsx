interface Props {
  label: string;
  value: string;
  sub?: string;
}

export function StatTile({ label, value, sub }: Props) {
  return (
    <div className="stat-tile">
      <p className="stat-label">{label}</p>
      <p className="stat-value">{value}</p>
      {sub && <p className="stat-sub">{sub}</p>}
    </div>
  );
}
