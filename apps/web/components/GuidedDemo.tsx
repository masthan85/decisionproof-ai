"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";

/** Step-by-step presenter panel for the synthetic demonstration. Every action calls the real workflow. */
export default function GuidedDemo({ eventId, version, onChange }: { eventId: number; version: number; onChange: () => void }) {
  const [clar, setClar] = useState<any[]>([]);
  const [busy, setBusy] = useState("");
  const [err, setErr] = useState("");
  const load = () => api(`/api/events/${eventId}/clarifications`).then(setClar).catch(() => {});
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
    <section className="sheet pad stack" aria-labelledby="guide">
      <h2 id="guide" className="t-h2">Guided demonstration</h2>
      <ol className="t-small" style={{ paddingLeft: 18, display: "grid", gap: 8 }}>
        <li>Read the headline finding: the cheapest-looking licence is not the cheapest supplier.</li>
        <li>Use the break-even rail: try £4,999.99, £5,000 and £5,000.01. Nothing is saved.</li>
        <li>Select any figure in the cost table to open its source.</li>
        <li>
          Approve the one question that can change the decision.{" "}
          {draft ? <button className="btn" disabled={!!busy} onClick={() => act("approve", () => api(`/api/clarifications/${draft.id}`, { method: "POST", json: { action: "approve" } }))}>
            Approve the question to Supplier D</button> : sent ? <span className="t-muted">Sent to Supplier D&rsquo;s sandbox inbox.</span>
            : answered.length ? <span className="t-muted">Answered.</span> : <span className="t-muted">No question needed.</span>}
        </li>
        <li>
          Answer as Supplier D. These buttons are a <strong>simulated supplier reply</strong> in the sandbox; the reply goes through the same
          checks as a real one.{" "}
          {sent ? (<span className="row" style={{ display: "inline-flex", marginTop: 6 }}>
            <button className="btn" disabled={!!busy} onClick={() => reply("Our fixed price for data migration is £7,500.")}>Reply £7,500</button>
            <button className="btn" disabled={!!busy} onClick={() => reply("Our fixed price for data migration is £3,000.")}>Reply £3,000</button>
            <button className="btn" disabled={!!busy} onClick={() => reply("Migration will cost between £3,000 and £9,000.")}>Reply with a range</button>
          </span>) : <span className="t-muted">Available once the question is sent.</span>}
        </li>
        <li>Switch person to Daniel Okafor and approve on <Link href={`/events/${eventId}/report`}>Report and approval</Link>.</li>
      </ol>
      {err && <p role="alert" className="notice hold t-small">{err}</p>}
    </section>
  );
}
