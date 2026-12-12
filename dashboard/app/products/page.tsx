"use client";
import { useEffect, useState } from "react";
import { apiGet } from "@/lib/api";

export default function ProductsPage() {
  const [data, setData] = useState<any>(null);
  useEffect(() => { apiGet("/api/v1/analytics/products").then(setData).catch(console.error); }, []);
  if (!data) return <p>Loading…</p>;
  return (
    <div>
      <h2>Product Intelligence</h2>
      <div className="banner">{data.disclaimer}</div>
      <div className="card">
        <h3>Temporal recommendation metrics</h3>
        <pre style={{ fontSize: 13 }}>{JSON.stringify(data.metrics, null, 2)}</pre>
      </div>
      <div className="card" style={{ marginTop: 16 }}>
        <h3>Sample recommendations</h3>
        <table>
          <thead><tr><th>Customer</th><th>Product</th><th>Score</th><th>Type</th><th>Reason</th></tr></thead>
          <tbody>
            {(data.sample || []).slice(0, 20).map((r: any, i: number) => (
              <tr key={i}>
                <td>{r.customer_id}</td>
                <td>{r.product_id}</td>
                <td>{Number(r.score).toFixed(3)}</td>
                <td>{r.type}</td>
                <td>{r.reason}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
