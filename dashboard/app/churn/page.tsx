"use client";
import { useEffect, useState } from "react";
import { apiGet } from "@/lib/api";

export default function ChurnPage() {
  const [data, setData] = useState<any>(null);
  useEffect(() => { apiGet("/api/v1/analytics/churn").then(setData).catch(console.error); }, []);
  if (!data) return <p>Loading…</p>;
  return (
    <div>
      <h2>Retention & Churn</h2>
      <div className="banner">{data.disclaimer}</div>
      <div className="grid">
        <div className="card"><h3>At-risk</h3><div className="value">{data.n_at_risk}</div></div>
        <div className="card"><h3>Mean churn p</h3><div className="value">{data.mean_proba?.toFixed?.(2)}</div></div>
        <div className="card"><h3>Selected model</h3><div className="value" style={{ fontSize: "1.1rem" }}>{data.model?.selected_model}</div></div>
      </div>
      <div className="card" style={{ marginTop: 16 }}>
        <h3>Model comparison (holdout)</h3>
        <table>
          <thead><tr><th>Model</th><th>Selected</th><th>CV mean</th><th>Holdout ROC-AUC</th><th>PR-AUC</th><th>F1</th></tr></thead>
          <tbody>
            {(data.metrics_table || []).map((r: any) => (
              <tr key={r.model}>
                <td>{r.model}</td>
                <td>{String(r.selected)}</td>
                <td>{r.cv_mean?.toFixed?.(3)}</td>
                <td>{r.holdout_roc_auc?.toFixed?.(3)}</td>
                <td>{r.holdout_pr_auc?.toFixed?.(3)}</td>
                <td>{r.holdout_f1?.toFixed?.(3)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="muted">Curves saved under artifacts/churn (ROC, PR, calibration, CV train/valid).</p>
      </div>
      <div className="card" style={{ marginTop: 16 }}>
        <h3>Top risk customers</h3>
        <table>
          <thead><tr><th>Customer</th><th>Churn p</th></tr></thead>
          <tbody>
            {(data.top_risk || []).slice(0, 15).map((r: any) => (
              <tr key={r.customer_id}><td>{r.customer_id}</td><td>{r.churn_proba?.toFixed?.(3)}</td></tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
