"use client";

import { useEffect, useState } from "react";
import { apiGet } from "@/lib/api";

export default function OverviewPage() {
  const [data, setData] = useState<any>(null);
  const [err, setErr] = useState("");

  useEffect(() => {
    apiGet("/api/v1/analytics/overview")
      .then(setData)
      .catch((e) => setErr(String(e.message || e)));
  }, []);

  if (err) return <p>API error: {err}. Start uvicorn and run train_all.py first.</p>;
  if (!data) return <p>Loading overview…</p>;

  return (
    <div>
      <h2>Overview</h2>
      <div className="banner">{data.disclaimer}</div>
      <div className="grid">
        <div className="card"><h3>Customers</h3><div className="value">{data.n_customers}</div></div>
        <div className="card"><h3>At-risk (p≥0.5)</h3><div className="value">{data.n_at_risk}</div></div>
        <div className="card"><h3>Avg CLV (assumed)</h3><div className="value">{data.avg_clv?.toFixed?.(0) ?? "—"}</div></div>
        <div className="card"><h3>Segments</h3><div className="value">{data.n_segments}</div></div>
        <div className="card"><h3>Reward cost (draft)</h3><div className="value">{data.reward_cost?.toFixed?.(0) ?? 0}</div></div>
      </div>
      <div className="card" style={{ marginTop: "1rem" }}>
        <h3>Selected models</h3>
        <pre style={{ whiteSpace: "pre-wrap", fontSize: 12 }}>
          {JSON.stringify(
            {
              churn: data.model_cards?.churn?.selected_model,
              clv: data.model_cards?.clv?.selected_model,
              kmeans_k: data.model_cards?.kmeans?.k,
              uplift_qini: data.model_cards?.uplift?.holdout?.qini,
            },
            null,
            2
          )}
        </pre>
      </div>
    </div>
  );
}
