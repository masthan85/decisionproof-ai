"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Shell, { useUser } from "@/components/Shell";
import { api, STATE_TONE, when } from "@/lib/api";

type Ev = { id: number; title: string; stage: string; is_demo: boolean; state: string | null; state_label: string | null;
  recommended: string | null; suppliers: number; documents: number; created_at: string; award: any };

export default function Events() {
  const [events, setEvents] = useState<Ev[]>([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("");
  const [title, setTitle] = useState("");
  const [confirmDelete, setConfirmDelete] = useState<number | null>(null);
  async function remove(id: number) {
    setError("");
    try { await api(`/api/events/${id}`, { method: "DELETE" }); setConfirmDelete(null); load(); } catch (e: any) { setError(e.message); }
  }
  const [req, setReq] = useState("");
  const user = useUser();
  const router = useRouter();
  const load = () => api<Ev[]>("/api/events").then(setEvents).catch((e) => setError(e.message));
  useEffect(() => { load(); }, []);

  async function startDemo() {
    setBusy("demo"); setError("");
    try {
      const { event_id } = await api("/api/demo/reset", { method: "POST" });
      await api(`/api/events/${event_id}/criteria/approve`, { method: "POST" });
      await api(`/api/events/${event_id}/rfq/approve`, { method: "POST", json: {} });
      await api(`/api/demo/${event_id}/load-responses`, { method: "POST" });
      router.push(`/events/${event_id}`);
    } catch (e: any) { setError(e.message); setBusy(""); }
  }
  async function create(e: React.FormEvent) {
    e.preventDefault(); setBusy("new"); setError("");
    try {
      const r = await api("/api/events", { method: "POST", json: { title, requirement: req } });
      router.push(`/events/${r.id}/setup`);
    } catch (e: any) { setError(e.message); setBusy(""); }
  }
  const buyer = user?.role === "buyer";
  return (
    <Shell>
      <div className="stack">
        <h1 className="t-h1">Sourcing events</h1>
        {error && <p role="alert" className="notice hold">{error}</p>}
        {buyer && (
          <section className="sheet pad stack" aria-labelledby="demo">
            <h2 id="demo" className="t-h2">Run the guided demonstration</h2>
            <p className="measure t-muted">
              Creates a fresh event for an enterprise data platform, approves the criteria and request for quotation, and
              loads four synthetic supplier responses: a PDF, a spreadsheet with an email, a PDF carrying a hidden instruction,
              and a Word document with a missing migration price. Every result after that is computed live.
            </p>
            <div><button className="btn primary" onClick={startDemo} disabled={!!busy}>{busy === "demo" ? "Preparing the event…" : "Start the demonstration"}</button></div>
          </section>
        )}
        <section aria-labelledby="list">
          <h2 id="list" className="t-h2">All events</h2>
          {events.length === 0 ? (
            <p className="t-muted" style={{ marginTop: 8 }}>No events yet. {buyer ? "Start the demonstration or create an event below." : "A buyer creates events."}</p>
          ) : (
            <div className="sheet scroll-x" style={{ marginTop: 10 }}>
              <table className="ledger">
                <thead><tr><th>Event</th><th>Status</th><th>Recommended</th><th>Documents</th><th>Created</th>{buyer && <th><span className="sr-only">Actions</span></th>}</tr></thead>
                <tbody>
                  {events.map((e) => (
                    <tr key={e.id}>
                      <td><Link href={`/events/${e.id}`}>{e.title}</Link>{e.is_demo && <span className="t-small t-muted"> (synthetic)</span>}</td>
                      <td>{e.award?.stale ? <span className="stamp tone-caution">Approval stale</span> : e.award ? <span className="stamp tone-proof">Awarded to {e.award.supplier ?? "none"}</span> : e.state ?
                        <span className={`stamp tone-${STATE_TONE[e.state] ?? "neutral"}`}>{e.state_label}</span> : <span className="t-muted">{e.stage}</span>}</td>
                      <td>{e.recommended ?? "None yet"}</td>
                      <td>{e.documents}</td>
                      <td className="t-muted">{when(e.created_at)}</td>
                      {buyer && <td>{confirmDelete === e.id
                        ? <span className="row" style={{ justifyContent: "flex-end" }}><button className="btn danger" onClick={() => remove(e.id)}>Delete documents and analysis</button>
                            <button className="btn quiet" onClick={() => setConfirmDelete(null)}>Keep</button></span>
                        : <button className="btn quiet" onClick={() => setConfirmDelete(e.id)} aria-label={`Delete ${e.title}`}>Delete</button>}</td>}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
        {buyer && (
          <form className="sheet pad stack" onSubmit={create} aria-labelledby="new">
            <h2 id="new" className="t-h2">Create an event</h2>
            <label className="field"><span>Title</span>
              <input className="input" value={title} onChange={(e) => setTitle(e.target.value)} required minLength={3} maxLength={200} /></label>
            <label className="field"><span>What do you need to buy? Describe it in your own words.</span>
              <textarea className="input" rows={4} value={req} onChange={(e) => setReq(e.target.value)} required minLength={20} maxLength={8000} /></label>
            <div><button className="btn" disabled={!!busy}>{busy === "new" ? "Creating…" : "Create event"}</button></div>
          </form>
        )}
      </div>
    </Shell>
  );
}
