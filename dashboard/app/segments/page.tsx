"use client";
import { useEffect, useState } from "react";
import { apiGet } from "@/lib/api";
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer } from "recharts";

export default function SegmentsPage() {
  const [data, setData] = useState<any>(null);
  useEffect(() => { apiGet("/api/v1/analytics/segments").then(setData).catch(console.error); }, []);
  if (!data) return <p>Loading…</p>;
  return (
    <div>
      <h2>Segmentation</h2>
      <div className="banner">{data.disclaimer}</div>
      <div className="card" style={{ height: 280, marginBottom: 16 }}>
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data.segments}>
            <XAxis dataKey="segment" />
            <YAxis />
            <Tooltip />
            <Bar dataKey="n_customers" fill="#0f766e" />
          </BarChart>
        </ResponsiveContainer>
      </div>
      <div className="card">
        <h3>RFM segments</h3>
        <table>
          <thead><tr><th>Segment</th><th>N</th><th>Recency</th><th>Frequency</th><th>Monetary</th></tr></thead>
          <tbody>
            {data.segments.map((r: any) => (
              <tr key={r.segment}>
                <td>{r.segment}</td>
                <td>{r.n_customers}</td>
                <td>{r.avg_recency?.toFixed?.(1)}</td>
                <td>{r.avg_frequency?.toFixed?.(1)}</td>
                <td>{r.avg_monetary?.toFixed?.(0)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="muted">K-Means k={data.kmeans?.k}, silhouette={data.kmeans?.silhouette?.toFixed?.(3)}, stability ARI={data.kmeans?.stability?.mean_ari?.toFixed?.(3)}</p>
      </div>
    </div>
  );
}
