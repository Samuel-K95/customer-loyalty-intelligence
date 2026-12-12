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
import { apiGet, apiPost } from "@/lib/api";
import { fmt, pct } from "@/lib/format";

export default function ExperimentsPage() {
  const [results, setResults] = useState<any>(null);
  useEffect(() => {
    apiPost("/api/v1/experiments", { name: "demo", holdout: 0.2 }).catch(console.error);
    apiGet("/api/v1/experiments/demo/results").then(setResults).catch(console.error);
  }, []);

  const m = results?.criteo_methodology_metrics || {};
  const bars = useMemo(
    () => [
      { metric: "AUUC", value: Number(m.auuc) || 0 },
      { metric: "AUUC random", value: Number(m.auuc_random) || 0 },
      { metric: "Qini", value: Number(m.qini) || 0 },
      { metric: "ATE", value: Number(m.ate) || 0 },
    ],
    [m]
  );

  if (!results) return <p>Loading…</p>;

  return (
    <div>
      <h2>Experimentation</h2>
      <div className="banner">{results.disclaimer}</div>
      <p className="muted">{results.note}</p>

      <div className="grid">
        <MetricCard label="Sample size" value={fmt(m.n)} />
        <MetricCard label="Treatment rate" value={pct(m.treatment_rate)} />
        <MetricCard label="Conversion rate" value={pct(m.conversion_rate)} />
        <MetricCard label="Qini" value={m.qini != null ? Number(m.qini).toFixed(4) : "—"} />
      </div>

      <div className="card section">
        <h3>Uplift methodology metrics (Criteo / synthetic — not grocery RCT)</h3>
        <div className="chart-box">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={bars}>
              <CartesianGrid strokeDasharray="3 3" vertical={false} />
              <XAxis dataKey="metric" />
              <YAxis />
              <Tooltip />
              <Bar dataKey="value" fill="#0369a1" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  );
}
