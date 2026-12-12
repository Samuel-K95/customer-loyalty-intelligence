"use client";
import { useState } from "react";
import { apiGet } from "@/lib/api";

export default function CustomersPage() {
  const [id, setId] = useState("");
  const [profile, setProfile] = useState<any>(null);
  const [err, setErr] = useState("");

  async function load() {
    setErr("");
    try {
      const p = await apiGet(`/api/v1/customers/${id}/profile`);
      setProfile(p);
    } catch (e: any) {
      setErr(e.message);
      setProfile(null);
    }
  }

  return (
    <div>
      <h2>Customer Intelligence</h2>
      <div className="banner">Look up a customer_id from the prototype tenant (household key).</div>
      <input value={id} onChange={(e) => setId(e.target.value)} placeholder="customer_id" />
      <button className="btn" onClick={load}>Load profile</button>
      {err && <p>{err}</p>}
      {profile && (
        <div className="card" style={{ marginTop: 16 }}>
          <pre style={{ whiteSpace: "pre-wrap", fontSize: 12 }}>{JSON.stringify(profile, null, 2)}</pre>
        </div>
      )}
    </div>
  );
}
