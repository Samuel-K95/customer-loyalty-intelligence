"use client";
import { useEffect, useState } from "react";
import { apiGet } from "@/lib/api";

export default function ClvPage() {
  const [data, setData] = useState<any>(null);
  useEffect(() => { apiGet("/api/v1/analytics/clv").then(setData).catch(console.error); }, []);
  if (!data) return <p>Loading…</p>;
  return (
    <div>
      <h2>Customer Lifetime Value</h2>
      <div className="banner">{data.disclaimer} Profit CLV uses assumed margins.</div>
      <div className="grid">
        <div className="card"><h3>Avg profit CLV (assumed)</h3><div className="value">{data.avg_clv_profit_assumed?.toFixed?.(0)}</div></div>
        <div className="card"><h3>Avg revenue CLV</h3><div className="value">{data.avg_clv_revenue?.toFixed?.(0)}</div></div>
        <div className="card"><h3>Selected model</h3><div className="value" style={{ fontSize: "1.1rem" }}>{data.model?.selected_model}</div></div>
      </div>
      <div className="card" style={{ marginTop: 16 }}>
        <h3>Model comparison</h3>
        <table>
          <thead><tr><th>Model</th><th>Selected</th><th>CV mean</th><th>Holdout MAE</th><th>RMSE</th></tr></thead>
          <tbody>
            {(data.metrics_table || []).map((r: any) => (
              <tr key={r.model}>
                <td>{r.model}</td>
                <td>{String(r.selected)}</td>
                <td>{r.cv_mean?.toFixed?.(3)}</td>
                <td>{r.holdout_mae?.toFixed?.(1)}</td>
                <td>{r.holdout_rmse?.toFixed?.(1)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
