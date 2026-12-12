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

export default function ChurnPage() {
  const [data, setData] = useState<any>(null);
  useEffect(() => {
    apiGet("/api/v1/analytics/churn").then(setData).catch(console.error);
  }, []);

  const dist = useMemo(() => {
    if (!data?.distribution) return [];
    return Object.entries(data.distribution)
      .map(([bucket, n]) => ({ bucket: String(bucket), n: Number(n) }))
      .sort((a, b) => Number(a.bucket) - Number(b.bucket));
  }, [data]);

  const modelBars = useMemo(() => {
    return (data?.metrics_table || []).map((r: any) => ({
      model: r.model,
      roc: Number(r.holdout_roc_auc) || 0,
      pr: Number(r.holdout_pr_auc) || 0,
      selected: !!r.selected,
    }));
  }, [data]);

  const topRisk = useMemo(() => {
    return (data?.top_risk || []).slice(0, 12).map((r: any) => ({
      id: String(r.customer_id),
      churn: Number(r.churn_proba) || 0,
    }));
  }, [data]);

  if (!data) return <p>Loading…</p>;

  return (
    <div>
      <h2>Retention & Churn</h2>
      <div className="banner">{data.disclaimer}</div>

      <div className="grid">
        <MetricCard label="At-risk" value={fmt(data.n_at_risk)} />
        <MetricCard label="Mean churn p" value={pct(data.mean_proba)} />
        <MetricCard label="Selected model" value={data.model?.selected_model || "—"} />
      </div>

      <div className="row section">
        <div className="card">
          <h3>Probability distribution</h3>
          <div className="chart-box">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={dist}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="bucket" />
                <YAxis allowDecimals={false} />
                <Tooltip />
                <Bar dataKey="n" fill="#b45309" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
        <div className="card">
          <h3>Holdout model comparison</h3>
          <div className="chart-box">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={modelBars}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="model" tick={{ fontSize: 11 }} />
                <YAxis domain={[0, 1]} />
                <Tooltip />
                <Bar dataKey="roc" fill="#0f766e" name="ROC-AUC" radius={[4, 4, 0, 0]} />
                <Bar dataKey="pr" fill="#a8a29e" name="PR-AUC" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      <div className="card section">
        <h3>Top risk customers</h3>
        <div className="chart-box">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={topRisk} layout="vertical" margin={{ left: 20 }}>
              <CartesianGrid strokeDasharray="3 3" horizontal={false} />
              <XAxis type="number" domain={[0, 1]} />
              <YAxis type="category" dataKey="id" width={50} />
              <Tooltip formatter={(v: number) => pct(v)} />
              <Bar dataKey="churn" fill="#b45309" radius={[0, 4, 4, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="card section">
        <h3>Metrics table</h3>
        <table>
          <thead>
            <tr>
              <th>Model</th>
              <th>Selected</th>
              <th>CV mean</th>
              <th>ROC-AUC</th>
              <th>PR-AUC</th>
              <th>F1</th>
            </tr>
          </thead>
          <tbody>
            {(data.metrics_table || []).map((r: any) => (
              <tr key={r.model}>
                <td>{r.model}</td>
                <td>{r.selected ? <span className="badge">yes</span> : "no"}</td>
                <td>{Number(r.cv_mean).toFixed(3)}</td>
                <td>{Number(r.holdout_roc_auc).toFixed(3)}</td>
                <td>{Number(r.holdout_pr_auc).toFixed(3)}</td>
                <td>{Number(r.holdout_f1).toFixed(3)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
