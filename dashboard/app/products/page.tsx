"use client";

import { useEffect, useMemo, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import MetricCard from "@/components/MetricCard";
import { apiGet } from "@/lib/api";
import { fmt, pct } from "@/lib/format";

const COLORS = ["#0f766e", "#b45309", "#78716c", "#0369a1"];

export default function ProductsPage() {
  const [data, setData] = useState<any>(null);
  useEffect(() => {
    apiGet("/api/v1/analytics/products").then(setData).catch(console.error);
  }, []);

  const typeMix = useMemo(() => {
    const counts: Record<string, number> = {};
    for (const r of data?.sample || []) {
      const t = String(r.type || "other");
      counts[t] = (counts[t] || 0) + 1;
    }
    return Object.entries(counts).map(([type, n]) => ({ type, n }));
  }, [data]);

  const topScores = useMemo(() => {
    return [...(data?.sample || [])]
      .sort((a: any, b: any) => Number(b.score) - Number(a.score))
      .slice(0, 10)
      .map((r: any) => ({
        label: `${r.customer_id}:${r.product_id}`,
        score: Number(r.score) || 0,
        type: r.type,
      }));
  }, [data]);

  if (!data) return <p>Loading…</p>;
  const m = data.metrics || {};

  return (
    <div>
      <h2>Product Intelligence</h2>
      <div className="banner">{data.disclaimer}</div>

      <div className="grid">
        <MetricCard label="Recall@K" value={m["recall@10"] != null ? pct(m["recall@10"]) : "—"} />
        <MetricCard label="Precision@K" value={m["precision@10"] != null ? pct(m["precision@10"]) : "—"} />
        <MetricCard label="NDCG@K" value={m["ndcg@10"] != null ? Number(m["ndcg@10"]).toFixed(3) : "—"} />
        <MetricCard label="Eval customers" value={fmt(m.n_eval_customers)} />
      </div>

      <div className="row section">
        <div className="card">
          <h3>Recommendation type mix (sample)</h3>
          <div className="chart-box">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={typeMix} dataKey="n" nameKey="type" outerRadius={90} label>
                  {typeMix.map((_, i) => (
                    <Cell key={i} fill={COLORS[i % COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>
        <div className="card">
          <h3>Top scored recommendations</h3>
          <div className="chart-box">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={topScores} layout="vertical" margin={{ left: 40 }}>
                <CartesianGrid strokeDasharray="3 3" horizontal={false} />
                <XAxis type="number" />
                <YAxis type="category" dataKey="label" width={90} tick={{ fontSize: 10 }} />
                <Tooltip />
                <Bar dataKey="score" fill="#0f766e" radius={[0, 4, 4, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      <div className="card section">
        <h3>Sample recommendations</h3>
        <table>
          <thead>
            <tr>
              <th>Customer</th>
              <th>Product</th>
              <th>Score</th>
              <th>Type</th>
              <th>Reason</th>
            </tr>
          </thead>
          <tbody>
            {(data.sample || []).slice(0, 20).map((r: any, i: number) => (
              <tr key={i}>
                <td>{r.customer_id}</td>
                <td>{r.product_id}</td>
                <td>{Number(r.score).toFixed(3)}</td>
                <td><span className="badge">{r.type}</span></td>
                <td>{r.reason}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
