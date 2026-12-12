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
import { apiGet, apiPost } from "@/lib/api";
import { fmt, pct } from "@/lib/format";

const STATUS_COLORS: Record<string, string> = {
  draft: "#78716c",
  pending_approval: "#b45309",
  approved: "#0f766e",
  rejected: "#b91c1c",
};

export default function CampaignsPage() {
  const [list, setList] = useState<any[]>([]);
  const [form, setForm] = useState({
    name: "At-risk bakery retention",
    segment: "At risk",
    department: "BAKERY",
    reward_rate: 0.01,
    budget: 1000,
  });
  const [msg, setMsg] = useState("");

  async function refresh() {
    setList(await apiGet("/api/v1/campaigns"));
  }
  useEffect(() => {
    refresh().catch(console.error);
  }, []);

  async function create() {
    const res = await apiPost("/api/v1/campaigns", { ...form, payload: { holdout_pct: 0.2 } });
    setMsg(res.message);
    await refresh();
  }

  const statusMix = useMemo(() => {
    const counts: Record<string, number> = {};
    for (const c of list) {
      const s = String(c.status || "draft");
      counts[s] = (counts[s] || 0) + 1;
    }
    return Object.entries(counts).map(([status, n]) => ({ status, n }));
  }, [list]);

  const budgetBars = useMemo(
    () =>
      list.slice(0, 12).map((c) => ({
        name: String(c.name || c.id).slice(0, 18),
        budget: Number(c.budget) || 0,
        rate: Number(c.reward_rate) || 0,
      })),
    [list]
  );

  const totalBudget = list.reduce((a, c) => a + (Number(c.budget) || 0), 0);

  return (
    <div>
      <h2>Campaign Studio</h2>
      <div className="banner">Drafts only. Delivery is disabled. Margin assumptions required before approve.</div>

      <div className="grid">
        <MetricCard label="Campaigns" value={fmt(list.length)} />
        <MetricCard label="Total draft budget" value={fmt(totalBudget, 0)} />
        <MetricCard
          label="Statuses"
          value={statusMix.map((s) => s.status).join(", ") || "—"}
        />
      </div>

      <div className="card section">
        <h3>New draft</h3>
        <div className="search-row" style={{ marginBottom: 0 }}>
          <input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="Name" />
          <input value={form.segment} onChange={(e) => setForm({ ...form, segment: e.target.value })} placeholder="Segment" />
          <input value={form.department} onChange={(e) => setForm({ ...form, department: e.target.value })} placeholder="Department" />
          <input
            type="number"
            step="0.005"
            value={form.reward_rate}
            onChange={(e) => setForm({ ...form, reward_rate: Number(e.target.value) })}
            title="Reward rate"
          />
          <input
            type="number"
            value={form.budget}
            onChange={(e) => setForm({ ...form, budget: Number(e.target.value) })}
            title="Budget"
          />
          <button className="btn" onClick={create}>Create draft</button>
        </div>
        {msg && <p className="muted" style={{ marginTop: 8 }}>{msg}</p>}
      </div>

      {list.length > 0 && (
        <div className="row section">
          <div className="card">
            <h3>Budget by campaign</h3>
            <div className="chart-box">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={budgetBars}>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} />
                  <XAxis dataKey="name" tick={{ fontSize: 10 }} />
                  <YAxis />
                  <Tooltip />
                  <Bar dataKey="budget" fill="#0f766e" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
          <div className="card">
            <h3>Status mix</h3>
            <div className="chart-box">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie data={statusMix} dataKey="n" nameKey="status" outerRadius={90} label>
                    {statusMix.map((s, i) => (
                      <Cell key={i} fill={STATUS_COLORS[s.status] || "#a8a29e"} />
                    ))}
                  </Pie>
                  <Tooltip />
                </PieChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>
      )}

      <div className="card section">
        <h3>Campaigns</h3>
        <table>
          <thead>
            <tr>
              <th>ID</th>
              <th>Name</th>
              <th>Segment</th>
              <th>Dept</th>
              <th>Rate</th>
              <th>Budget</th>
              <th>Status</th>
            </tr>
          </thead>
          <tbody>
            {list.map((c) => (
              <tr key={c.id}>
                <td>{c.id}</td>
                <td>{c.name}</td>
                <td>{c.segment}</td>
                <td>{c.department}</td>
                <td>{pct(c.reward_rate)}</td>
                <td>{fmt(c.budget, 0)}</td>
                <td>
                  <span className="badge">{c.status}</span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
