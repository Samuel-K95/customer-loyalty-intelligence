"use client";
import { useEffect, useState } from "react";
import { apiGet, apiPost } from "@/lib/api";

export default function ExperimentsPage() {
  const [results, setResults] = useState<any>(null);
  useEffect(() => {
    apiPost("/api/v1/experiments", { name: "demo", holdout: 0.2 }).catch(console.error);
    apiGet("/api/v1/experiments/demo/results").then(setResults).catch(console.error);
  }, []);
  if (!results) return <p>Loading…</p>;
  return (
    <div>
      <h2>Experimentation</h2>
      <div className="banner">{results.disclaimer}</div>
      <p className="muted">{results.note}</p>
      <div className="card">
        <h3>Criteo methodology metrics (not grocery RCT)</h3>
        <pre style={{ fontSize: 13 }}>{JSON.stringify(results.criteo_methodology_metrics, null, 2)}</pre>
      </div>
    </div>
  );
}
