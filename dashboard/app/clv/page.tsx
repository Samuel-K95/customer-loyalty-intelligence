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
import { fmt } from "@/lib/format";

export default function ClvPage() {
  const [data, setData] = useState<any>(null);
  useEffect(() => {
    apiGet("/api/v1/analytics/clv").then(setData).catch(console.error);
  }, []);

  const top = useMemo(
    () =>
      (data?.top || []).slice(0, 12).map((r: any) => ({
        id: String(r.customer_id),
        profit: Number(r.clv_profit_assumed) || 0,
        revenue: Number(r.clv_revenue) || 0,
      })),
    [data]
  );

  const modelBars = useMemo(
    () =>
      (data?.metrics_table || []).map((r: any) => ({
        model: r.model,
        mae: Number(r.holdout_mae) || 0,
        selected: !!r.selected,
      })),
    [data]
  );

  if (!data) return <p>Loading…</p>;

  return (
    <div>
      <h2>Customer Lifetime Value</h2>
      <div className="banner">{data.disclaimer} Profit CLV uses assumed margins.</div>

      <div className="grid">
        <MetricCard label="Avg profit CLV (assumed)" value={fmt(data.avg_clv_profit_assumed, 0)} />
        <MetricCard label="Avg revenue CLV" value={fmt(data.avg_clv_revenue, 0)} />
        <MetricCard label="Selected model" value={data.model?.selected_model || "—"} />
      </div>

      <div className="row section">
        <div className="card">
          <h3>Top customers by assumed profit CLV</h3>
          <div className="chart-box">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={top} layout="vertical" margin={{ left: 20 }}>
                <CartesianGrid strokeDasharray="3 3" horizontal={false} />
                <XAxis type="number" />
                <YAxis type="category" dataKey="id" width={50} />
                <Tooltip />
                <Bar dataKey="profit" fill="#0f766e" name="Profit CLV" radius={[0, 4, 4, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
        <div className="card">
          <h3>Holdout MAE by model (lower is better)</h3>
          <div className="chart-box">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={modelBars}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="model" tick={{ fontSize: 11 }} />
                <YAxis />
                <Tooltip />
                <Bar dataKey="mae" fill="#78716c" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      <div className="card section">
        <h3>Model comparison</h3>
        <table>
          <thead>
            <tr>
              <th>Model</th>
              <th>Selected</th>
              <th>CV mean</th>
              <th>Holdout MAE</th>
              <th>RMSE</th>
            </tr>
          </thead>
          <tbody>
            {(data.metrics_table || []).map((r: any) => (
              <tr key={r.model}>
                <td>{r.model}</td>
                <td>{r.selected ? <span className="badge">yes</span> : "no"}</td>
                <td>{Number(r.cv_mean).toFixed(3)}</td>
                <td>{Number(r.holdout_mae).toFixed(1)}</td>
                <td>{Number(r.holdout_rmse).toFixed(1)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
