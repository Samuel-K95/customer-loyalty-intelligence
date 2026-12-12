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

export default function RewardsPage() {
  const [data, setData] = useState<any>(null);
  useEffect(() => {
    apiGet("/api/v1/analytics/reward-economics").then(setData).catch(console.error);
  }, []);

  const summary = data?.summary || {};
  const chart = useMemo(() => {
    return (data?.allocations || []).slice(0, 15).map((r: any) => ({
      id: String(r.customer_id),
      cost: Number(r.reward_cost) || 0,
      net: Number(r.net) || 0,
    }));
  }, [data]);

  if (!data) return <p>Loading…</p>;

  return (
    <div>
      <h2>Reward Economics</h2>
      <div className="banner">{data.disclaimer}</div>

      <div className="grid">
        <MetricCard label="Budget" value={fmt(summary.budget, 0)} />
        <MetricCard label="Allocated customers" value={fmt(summary.n_allocated)} />
        <MetricCard label="Total reward cost" value={fmt(summary.total_reward_cost, 0)} />
        <MetricCard label="Expected net" value={fmt(summary.total_expected_net, 0)} />
        <MetricCard label="Budget utilization" value={pct(summary.budget_utilization)} />
      </div>

      <div className="card section">
        <h3>Top allocations: cost vs expected net</h3>
        <div className="chart-box" style={{ height: 320 }}>
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={chart}>
              <CartesianGrid strokeDasharray="3 3" vertical={false} />
              <XAxis dataKey="id" tick={{ fontSize: 11 }} />
              <YAxis />
              <Tooltip />
              <Bar dataKey="cost" fill="#78716c" name="Reward cost" radius={[4, 4, 0, 0]} />
              <Bar dataKey="net" fill="#0f766e" name="Expected net" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
        <p className="muted">{summary.note || summary.method}</p>
      </div>

      <div className="card section">
        <h3>Allocation table</h3>
        <table>
          <thead>
            <tr>
              <th>Customer</th>
              <th>Rate</th>
              <th>Cost</th>
              <th>Net</th>
              <th>Status</th>
            </tr>
          </thead>
          <tbody>
            {(data.allocations || []).slice(0, 25).map((r: any, i: number) => (
              <tr key={i}>
                <td>{r.customer_id}</td>
                <td>{pct(r.reward_rate)}</td>
                <td>{fmt(r.reward_cost, 2)}</td>
                <td>{fmt(r.net, 2)}</td>
                <td><span className="badge">{r.status}</span></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
