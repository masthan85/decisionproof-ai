"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";

/** Step-by-step presenter panel for the synthetic demonstration. Every action calls the real workflow. */
export default function GuidedDemo({ eventId, version, onChange }: { eventId: number; version: number; onChange: () => void }) {
  const [clar, setClar] = useState<any[]>([]);
  const [busy, setBusy] = useState("");
  const [err, setErr] = useState("");
  const [loading,setLoading]=useState(true);
  const load = () => api(`/api/events/${eventId}/clarifications`).then(setClar).catch(() => {
    setClar([]); setErr("Could not retrieve the supplier questions. Open Clarifications to check their status.");
  }).finally(()=>setLoading(false));
  useEffect(() => { load(); }, [eventId, version]);
  const open = clar.filter((c) => c.supplier === "Supplier D");
  const draft = open.find((c) => c.status === "draft");
  const sent = open.find((c) => c.status === "sent");
  const answered = open.filter((c) => c.status === "answered");
  async function act(label: string, fn: () => Promise<any>) {
    setBusy(label); setErr("");
    try { await fn(); await load(); onChange(); } catch (e: any) { setErr(e.message); } finally { setBusy(""); }
  }
  const reply = (text: string) => act(text, () => api(`/api/demo/${eventId}/simulate-reply`, { method: "POST", json: { supplier: "Supplier D", text } }));
  return (
    <section className="sheet pad demo-next" aria-labelledby="guide">
      <div className="dp-label">Guided demonstration</div>
      <h2 id="guide" className="t-h2" aria-live="polite">
        {loading?"Checking the next step…":draft?answered.length?"Ask for a firm price":"Clarify the migration cost":sent?"Try a supplier reply":answered.length?"Review the updated decision":"Review the evidence"}
      </h2>
      {draft ? <>
        <p>Check what Supplier D must confirm. Only an approved question reaches the demo inbox.</p>
        <button className="btn primary" disabled={!!busy} onClick={() => act("approve", () => api(`/api/clarifications/${draft.id}`, {method:"POST",json:{action:"approve"}}))}>
          Approve the question to Supplier D</button>
      </> : sent ? <>
        <p>Choose a simulated supplier reply. A range leaves the cost unresolved.</p>
        <div className="row">
          <button className="btn" disabled={!!busy} onClick={() => reply("Our fixed price for data migration is £7,500.")}>Reply £7,500</button>
          <button className="btn" disabled={!!busy} onClick={() => reply("Our fixed price for data migration is £3,000.")}>Reply £3,000</button>
          <button className="btn" disabled={!!busy} onClick={() => reply("Migration will cost between £3,000 and £9,000.")}>Reply with a range</button>
        </div>
      </> : !loading && <>
        <p>Check the cost breakdown and flagged issues. Switch to Daniel to review the award as approver.</p>
        <Link href={`/events/${eventId}/report`}>Open decision report →</Link>
      </>}
      {err && <p role="alert" className="notice hold t-small">{err}</p>}
    </section>
  );
}
