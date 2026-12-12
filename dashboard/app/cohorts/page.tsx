"use client";

import { useEffect, useMemo, useState } from "react";
import MetricCard from "@/components/MetricCard";
import { apiGet } from "@/lib/api";
import { fmt, pct } from "@/lib/format";

function heatColor(v: number | null | undefined) {
  if (v == null || Number.isNaN(Number(v))) return "transparent";
  const t = Math.max(0, Math.min(1, Number(v)));
  const alpha = 0.12 + t * 0.78;
  return `rgba(15, 118, 110, ${alpha})`;
}

export default function CohortsPage() {
  const [data, setData] = useState<any>(null);
  useEffect(() => {
    apiGet("/api/v1/analytics/cohorts").then(setData).catch(console.error);
  }, []);

  const heat = data?.heatmap || {};
  const cohorts = Object.keys(heat);
  const periods = cohorts.length ? Object.keys(heat[cohorts[0]] || {}) : [];

  const stats = useMemo(() => {
    const vals: number[] = [];
    for (const c of cohorts) {
      for (const p of periods) {
        const v = heat[c]?.[p];
        if (v != null && Number.isFinite(Number(v))) vals.push(Number(v));
      }
    }
    const p0 = cohorts
      .map((c) => Number(heat[c]?.[periods[0]]))
      .filter((v) => Number.isFinite(v));
    return {
      nCohorts: cohorts.length,
      nPeriods: periods.length,
      avgRetention: vals.length ? vals.reduce((a, b) => a + b, 0) / vals.length : null,
      avgPeriod0: p0.length ? p0.reduce((a, b) => a + b, 0) / p0.length : null,
    };
  }, [cohorts, periods, heat]);

  if (!data) return <p>Loading…</p>;

  return (
    <div>
      <h2>Cohort Analytics</h2>
      <div className="banner">{data.disclaimer}</div>
      <p className="muted">{data.definition}</p>

      <div className="grid">
        <MetricCard label="Cohorts" value={fmt(stats.nCohorts)} />
        <MetricCard label="Periods tracked" value={fmt(stats.nPeriods)} />
        <MetricCard
          label="Avg retention (all cells)"
          value={stats.avgRetention != null ? pct(stats.avgRetention) : "—"}
        />
        <MetricCard
          label="Avg period-0 retention"
          value={stats.avgPeriod0 != null ? pct(stats.avgPeriod0) : "—"}
        />
      </div>

      <div className="card section" style={{ overflowX: "auto" }}>
        <h3>Retention heatmap</h3>
        <table className="heat-table">
          <thead>
            <tr>
              <th>Cohort</th>
              {periods.map((p) => (
                <th key={p}>P{p}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {cohorts.map((c) => (
              <tr key={c}>
                <td>{c}</td>
                {periods.map((p) => {
                  const v = heat[c][p];
                  const n = v == null ? null : Number(v);
                  return (
                    <td
                      key={p}
                      className="heat-cell"
                      style={{ background: heatColor(n) }}
                      title={n == null ? "n/a" : pct(n)}
                    >
                      {n == null ? "—" : `${(n * 100).toFixed(0)}%`}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
