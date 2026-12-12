import type { ReactNode } from "react";

export default function MetricCard({
  label,
  value,
  hint,
}: {
  label: string;
  value: ReactNode;
  hint?: string;
}) {
  return (
    <div className="card">
      <h3>{label}</h3>
      <div className="value">{value}</div>
      {hint ? <p className="muted" style={{ margin: "0.35rem 0 0" }}>{hint}</p> : null}
    </div>
  );
}
