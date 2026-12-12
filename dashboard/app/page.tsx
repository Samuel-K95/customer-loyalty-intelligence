"use client";

import { useEffect, useMemo, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import MetricCard from "@/components/MetricCard";
import { apiGet } from "@/lib/api";
import { fmt, pct } from "@/lib/format";

export default function OverviewPage() {
  const [data, setData] = useState<any>(null);
  const [err, setErr] = useState("");

  useEffect(() => {
    apiGet("/api/v1/analytics/overview")
      .then(setData)
      .catch((e) => setErr(String(e.message || e)));
  }, []);

  const modelRows = useMemo(() => {
    if (!data) return [];
    return [
      {
        label: "Churn",
        value: data.model_cards?.churn?.selected_model || "—",
        detail: data.model_cards?.churn?.candidates
          ? `best of ${data.model_cards.churn.candidates.length} candidates`
          : "",
      },
      {
        label: "CLV",
        value: data.model_cards?.clv?.selected_model || "—",
        detail: "selected by holdout MAE",
      },
      {
        label: "K-Means",
        value: data.model_cards?.kmeans?.k != null ? `k=${data.model_cards.kmeans.k}` : "—",
        detail: data.model_cards?.kmeans?.silhouette != null
          ? `silhouette ${Number(data.model_cards.kmeans.silhouette).toFixed(3)}`
          : "",
      },
      {
        label: "Uplift Qini",
        value: data.model_cards?.uplift?.holdout?.qini != null
          ? Number(data.model_cards.uplift.holdout.qini).toFixed(3)
          : "—",
        detail: "Criteo methodology only",
      },
    ];
  }, [data]);

  const riskShare = useMemo(() => {
    if (!data?.n_customers) return [];
    const atRisk = Number(data.n_at_risk || 0);
    const safe = Math.max(0, Number(data.n_customers) - atRisk);
    return [
      { group: "At risk", n: atRisk },
      { group: "Lower risk", n: safe },
    ];
  }, [data]);

  if (err) return <p>API error: {err}. Start uvicorn and run train_all.py first.</p>;
  if (!data) return <p>Loading overview…</p>;

  return (
    <div>
      <h2>Overview</h2>
      <div className="banner">{data.disclaimer}</div>

      <div className="grid">
        <MetricCard label="Customers" value={fmt(data.n_customers)} />
        <MetricCard
          label="At-risk (p≥0.5)"
          value={fmt(data.n_at_risk)}
          hint={data.n_customers ? pct(data.n_at_risk / data.n_customers) + " of base" : undefined}
        />
        <MetricCard label="Avg CLV (assumed)" value={fmt(data.avg_clv, 0)} />
        <MetricCard label="Segments" value={fmt(data.n_segments)} />
        <MetricCard label="Reward cost (draft)" value={fmt(data.reward_cost, 0)} />
      </div>

      <div className="row section">
        <div className="card">
          <h3>Risk mix</h3>
          <div className="chart-box">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={riskShare}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="group" />
                <YAxis allowDecimals={false} />
                <Tooltip />
                <Bar dataKey="n" fill="#0f766e" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card">
          <h3>Selected models</h3>
          <div className="kv" style={{ marginTop: 12 }}>
            {modelRows.map((r) => (
              <div key={r.label} style={{ display: "contents" }}>
                <span>{r.label}</span>
                <strong>
                  {r.value}
                  {r.detail ? <span className="muted"> · {r.detail}</span> : null}
                </strong>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
