"use client";

import { useMemo, useState } from "react";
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

export default function CustomersPage() {
  const [id, setId] = useState("2223");
  const [profile, setProfile] = useState<any>(null);
  const [err, setErr] = useState("");
  const [loading, setLoading] = useState(false);

  async function load() {
    setErr("");
    setLoading(true);
    try {
      const p = await apiGet(`/api/v1/customers/${id}/profile`);
      setProfile(p);
    } catch (e: any) {
      setErr(e.message);
      setProfile(null);
    } finally {
      setLoading(false);
    }
  }

  const windowSpend = useMemo(() => {
    if (!profile) return [];
    return [
      { window: "7d", spend: Number(profile.spend_last_7d || 0), visits: Number(profile.purchases_last_7d || 0) },
      { window: "30d", spend: Number(profile.spend_last_30d || 0), visits: Number(profile.purchases_last_30d || 0) },
      { window: "90d", spend: Number(profile.spend_last_90d || 0), visits: Number(profile.purchases_last_90d || 0) },
      { window: "180d", spend: Number(profile.spend_last_180d || 0), visits: Number(profile.purchases_last_180d || 0) },
    ];
  }, [profile]);

  const churn = Number(profile?.churn_proba);
  const recs = profile?.recommendations || [];

  return (
    <div>
      <h2>Customer Intelligence</h2>
      <div className="banner">
        Look up a household/customer id for tenant <code>fictional_mart</code>. Try <strong>2223</strong>.
      </div>

      <div className="search-row">
        <input
          value={id}
          onChange={(e) => setId(e.target.value)}
          placeholder="customer_id"
          onKeyDown={(e) => e.key === "Enter" && load()}
        />
        <button className="btn" onClick={load} disabled={loading}>
          {loading ? "Loading…" : "Load profile"}
        </button>
      </div>
      {err && <p className="muted">{err}</p>}

      {profile && (
        <>
          <div className="grid">
            <MetricCard label="Customer" value={profile.customer_id} hint={profile.segment || "Unsegmented"} />
            <MetricCard
              label="Churn probability"
              value={Number.isFinite(churn) ? pct(churn) : "—"}
              hint={churn >= 0.5 ? "At-risk threshold crossed" : "Below at-risk threshold"}
            />
            <MetricCard
              label="Assumed profit CLV"
              value={fmt(profile.clv?.clv_profit_assumed, 0)}
              hint={`Revenue CLV ${fmt(profile.clv?.clv_revenue, 0)}`}
            />
            <MetricCard
              label="Lifetime value"
              value={fmt(profile.avg_basket_value, 2)}
              hint={`${fmt(profile.frequency_lifetime)} lifetime visits`}
            />
          </div>

          <div className="row section">
            <div className="card">
              <h3>Recent spend by window</h3>
              <div className="chart-box">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={windowSpend}>
                    <CartesianGrid strokeDasharray="3 3" vertical={false} />
                    <XAxis dataKey="window" />
                    <YAxis />
                    <Tooltip />
                    <Bar dataKey="spend" fill="#0f766e" name="Spend" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="card">
              <h3>Behavioral snapshot</h3>
              <div className="kv" style={{ marginTop: 12 }}>
                <span>Segment</span><strong>{profile.segment || "—"}</strong>
                <span>Recency (days)</span><strong>{fmt(profile.recency_days)}</strong>
                <span>Tenure (days)</span><strong>{fmt(profile.tenure_days)}</strong>
                <span>Lifetime gap</span><strong>{fmt(profile.avg_days_between_purchases, 1)}</strong>
                <span>Unique products</span><strong>{fmt(profile.n_unique_products)}</strong>
                <span>Unique categories</span><strong>{fmt(profile.n_unique_categories)}</strong>
                <span>Spend trend 30d</span><strong>{fmt(profile.spend_trend_30d, 1)}</strong>
                <span>Visit trend 30d</span><strong>{fmt(profile.visit_trend_30d)}</strong>
              </div>
              {Number.isFinite(churn) && (
                <div style={{ marginTop: 16 }}>
                  <div className="muted" style={{ marginBottom: 6 }}>Churn risk meter</div>
                  <div className="bar-track">
                    <div
                      className={`bar-fill ${churn >= 0.5 ? "danger" : ""}`}
                      style={{ width: `${Math.min(100, churn * 100)}%` }}
                    />
                  </div>
                </div>
              )}
              {profile.rfm && (
                <div style={{ marginTop: 16 }}>
                  <span className="badge muted">R {profile.rfm.r_score}</span>{" "}
                  <span className="badge muted">F {profile.rfm.f_score}</span>{" "}
                  <span className="badge muted">M {profile.rfm.m_score}</span>
                </div>
              )}
            </div>
          </div>

          <div className="card section">
            <h3>Recommended products / replenishment</h3>
            {recs.length === 0 ? (
              <p className="muted">No cached recommendations for this customer in the sample artifact.</p>
            ) : (
              <table>
                <thead>
                  <tr>
                    <th>Product</th>
                    <th>Score</th>
                    <th>Type</th>
                    <th>Reason</th>
                  </tr>
                </thead>
                <tbody>
                  {recs.slice(0, 12).map((r: any, i: number) => (
                    <tr key={`${r.product_id}-${i}`}>
                      <td>{r.product_id}</td>
                      <td>
                        <div style={{ minWidth: 120 }}>
                          <div className="muted">{Number(r.score).toFixed(3)}</div>
                          <div className="bar-track">
                            <div
                              className="bar-fill"
                              style={{
                                width: `${Math.min(
                                  100,
                                  Math.max(4, Number(r.score) * (r.type === "popularity" ? 100 : 40))
                                )}%`,
                              }}
                            />
                          </div>
                        </div>
                      </td>
                      <td>
                        <span className={`badge ${r.type === "replenishment" ? "warn" : ""}`}>
                          {r.type}
                        </span>
                      </td>
                      <td>{r.reason}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </>
      )}
    </div>
  );
}
