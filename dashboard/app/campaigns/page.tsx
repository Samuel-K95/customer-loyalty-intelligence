"use client";
import { useEffect, useState } from "react";
import { apiGet, apiPost } from "@/lib/api";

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
  useEffect(() => { refresh().catch(console.error); }, []);

  async function create() {
    const res = await apiPost("/api/v1/campaigns", { ...form, payload: { holdout_pct: 0.2 } });
    setMsg(res.message);
    await refresh();
  }

  return (
    <div>
      <h2>Campaign Studio</h2>
      <div className="banner">Drafts only. Delivery is disabled. Margin assumptions required before approve.</div>
      <div className="card">
        <input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
        <input value={form.segment} onChange={(e) => setForm({ ...form, segment: e.target.value })} />
        <input value={form.department} onChange={(e) => setForm({ ...form, department: e.target.value })} />
        <input type="number" step="0.005" value={form.reward_rate}
          onChange={(e) => setForm({ ...form, reward_rate: Number(e.target.value) })} />
        <input type="number" value={form.budget}
          onChange={(e) => setForm({ ...form, budget: Number(e.target.value) })} />
        <button className="btn" onClick={create}>Create draft</button>
        {msg && <p className="muted">{msg}</p>}
      </div>
      <div className="card" style={{ marginTop: 16 }}>
        <table>
          <thead><tr><th>ID</th><th>Name</th><th>Segment</th><th>Dept</th><th>Rate</th><th>Budget</th><th>Status</th></tr></thead>
          <tbody>
            {list.map((c) => (
              <tr key={c.id}>
                <td>{c.id}</td><td>{c.name}</td><td>{c.segment}</td><td>{c.department}</td>
                <td>{c.reward_rate}</td><td>{c.budget}</td><td>{c.status}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
