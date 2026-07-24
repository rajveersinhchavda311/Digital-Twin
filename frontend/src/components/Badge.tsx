interface Props {
  kind: "good" | "warning" | "critical" | "neutral";
  children: React.ReactNode;
}

export function Badge({ kind, children }: Props) {
  return <span className={`badge badge-${kind}`}>{children}</span>;
}

export function driftTypeBadge(driftType: string) {
  const label = driftType.replace("_", " ");
  if (driftType === "noise" || driftType === "stable") {
    return <Badge kind="neutral">{label}</Badge>;
  }
  return <Badge kind="warning">{label}</Badge>;
}

export function outcomeBadge(outcome: string) {
  if (outcome === "confirmed") return <Badge kind="good">confirmed</Badge>;
  if (outcome === "reverted") return <Badge kind="critical">reverted</Badge>;
  if (outcome === "pending") return <Badge kind="warning">pending</Badge>;
  return <Badge kind="neutral">n/a</Badge>;
}
