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

export default function SegmentsPage() {
  const [data, setData] = useState<any>(null);
  useEffect(() => {
    apiGet("/api/v1/analytics/segments").then(setData).catch(console.error);
  }, []);

  const segments = data?.segments || [];
  const chart = useMemo(
    () =>
      segments.map((r: any) => ({
        segment: r.segment,
        n: Number(r.n_customers) || 0,
        monetary: Number(r.avg_monetary) || 0,
        frequency: Number(r.avg_frequency) || 0,
      })),
    [segments]
  );

  if (!data) return <p>Loading…</p>;

  const km = data.kmeans || {};
  const total = segments.reduce((a: number, r: any) => a + (Number(r.n_customers) || 0), 0);

  return (
    <div>
      <h2>Segmentation</h2>
      <div className="banner">{data.disclaimer}</div>

      <div className="grid">
        <MetricCard label="RFM segments" value={fmt(segments.length)} />
        <MetricCard label="Customers scored" value={fmt(total)} />
        <MetricCard label="K-Means k" value={km.k != null ? String(km.k) : "—"} />
        <MetricCard
          label="Silhouette"
          value={km.silhouette != null ? Number(km.silhouette).toFixed(3) : "—"}
          hint={
            km.stability?.mean_ari != null
              ? `stability ARI ${Number(km.stability.mean_ari).toFixed(3)}`
              : undefined
          }
        />
      </div>

      <div className="row section">
        <div className="card">
          <h3>Customers by RFM segment</h3>
          <div className="chart-box">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chart}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="segment" tick={{ fontSize: 11 }} />
                <YAxis allowDecimals={false} />
                <Tooltip />
                <Bar dataKey="n" fill="#0f766e" name="Customers" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
        <div className="card">
          <h3>Avg monetary by segment</h3>
          <div className="chart-box">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chart}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="segment" tick={{ fontSize: 11 }} />
                <YAxis />
                <Tooltip />
                <Bar dataKey="monetary" fill="#b45309" name="Avg monetary" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      <div className="card section">
        <h3>RFM segment detail</h3>
        <table>
          <thead>
            <tr>
              <th>Segment</th>
              <th>N</th>
              <th>Recency</th>
              <th>Frequency</th>
              <th>Monetary</th>
            </tr>
          </thead>
          <tbody>
            {segments.map((r: any) => (
              <tr key={r.segment}>
                <td>{r.segment}</td>
                <td>{fmt(r.n_customers)}</td>
                <td>{Number(r.avg_recency).toFixed(1)}</td>
                <td>{Number(r.avg_frequency).toFixed(1)}</td>
                <td>{fmt(r.avg_monetary, 0)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
