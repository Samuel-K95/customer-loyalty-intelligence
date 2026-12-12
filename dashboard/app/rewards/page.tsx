"use client";
import { useEffect, useState } from "react";
import { apiGet } from "@/lib/api";

export default function RewardsPage() {
  const [data, setData] = useState<any>(null);
  useEffect(() => { apiGet("/api/v1/analytics/reward-economics").then(setData).catch(console.error); }, []);
  if (!data) return <p>Loading…</p>;
  return (
    <div>
      <h2>Reward Economics</h2>
      <div className="banner">{data.disclaimer}</div>
      <div className="card">
        <h3>Allocation summary (greedy heuristic)</h3>
        <pre style={{ fontSize: 13 }}>{JSON.stringify(data.summary, null, 2)}</pre>
      </div>
      <div className="card" style={{ marginTop: 16 }}>
        <table>
          <thead><tr><th>Customer</th><th>Rate</th><th>Cost</th><th>Net</th><th>Status</th></tr></thead>
          <tbody>
            {(data.allocations || []).slice(0, 25).map((r: any, i: number) => (
              <tr key={i}>
                <td>{r.customer_id}</td>
                <td>{r.reward_rate}</td>
                <td>{Number(r.reward_cost).toFixed(2)}</td>
                <td>{Number(r.net).toFixed(2)}</td>
                <td>{r.status}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
