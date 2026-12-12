"use client";
import { useEffect, useState } from "react";
import { apiGet } from "@/lib/api";

export default function CohortsPage() {
  const [data, setData] = useState<any>(null);
  useEffect(() => { apiGet("/api/v1/analytics/cohorts").then(setData).catch(console.error); }, []);
  if (!data) return <p>Loading…</p>;
  const heat = data.heatmap || {};
  const cohorts = Object.keys(heat);
  const periods = cohorts.length ? Object.keys(heat[cohorts[0]] || {}) : [];
  return (
    <div>
      <h2>Cohort Analytics</h2>
      <div className="banner">{data.disclaimer}</div>
      <p className="muted">{data.definition}</p>
      <div className="card" style={{ overflowX: "auto" }}>
        <table>
          <thead>
            <tr>
              <th>Cohort</th>
              {periods.map((p) => <th key={p}>P{p}</th>)}
            </tr>
          </thead>
          <tbody>
            {cohorts.map((c) => (
              <tr key={c}>
                <td>{c}</td>
                {periods.map((p) => {
                  const v = heat[c][p];
                  return <td key={p}>{v == null ? "—" : `${(v * 100).toFixed(0)}%`}</td>;
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
