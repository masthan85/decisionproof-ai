"use client";
import { useState } from "react";
import { api } from "@/lib/api";

type Check = { id: string; label: string; status: "pass" | "attention" | "not_done"; detail: string; required: boolean };
type Pack = {
  version: number | null; ready: boolean; checks: Check[];
  stress: null | { margins: { rival: string; note: string }[]; terms: { months: number; recommended: string | null }[] };
  negotiation: { supplier: string; points: { category: string; above_lowest: string | null; above_display?: string; ask: string; source: string | null }[];
    clauses: { label: string; quote: string; question: string }[] }[];
};

const STATUS = { pass: "Passed", attention: "Needs attention", not_done: "Not done" };

export default function Assurance({ id, version }: { id: number; version: number }) {
  const [pack, setPack] = useState<Pack | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function check() {
    setBusy(true); setError("");
    try { setPack(await api<Pack>(`/api/events/${id}/assurance`)); }
    catch (e: any) { setError(e.message); }
    finally { setBusy(false); }
  }
  const stale = pack && pack.version !== version;
  return (
    <section className="sheet pad stack" aria-labelledby="assure">
      <h2 id="assure" className="t-h2">Before you approve</h2>
      <p className="t-small t-muted measure">Checks what has been verified, what would change the answer and where to negotiate. It uses no model and changes nothing.</p>
      <div className="row"><button className="btn" onClick={check} disabled={busy}>{busy ? "Checking…" : pack ? "Check again" : "Run the checks"}</button></div>
      {error && <p role="alert" className="notice hold">{error}</p>}
      {stale && <p className="notice caution">These results are for an earlier version. Check again.</p>}
      {pack && (
        <>
          <p role="status" className={`notice ${pack.ready ? "" : "caution"}`}><strong>{pack.ready ? "Ready for an approver to review." : "Not ready for approval yet."}</strong></p>
          <ul className="list-plain">
            {pack.checks.map((c) => (
              <li key={c.id}><strong>{c.label}:</strong> {STATUS[c.status]}{c.required ? "" : " (optional)"}. <span className="t-small t-muted">{c.detail}</span></li>
            ))}
          </ul>
          {pack.stress && (
            <div className="stack">
              <h3 className="t-h3">What would change the answer</h3>
              <ul className="list-plain">{pack.stress.margins.map((m) => <li key={m.rival}>{m.note}</li>)}</ul>
              <p className="t-small">Over other contract lengths: {pack.stress.terms.map((t) => `${t.months} months, ${t.recommended ?? "no recommendation"}`).join("; ")}.</p>
            </div>
          )}
          {pack.negotiation.length > 0 && (
            <div className="stack">
              <h3 className="t-h3">Points to negotiate</h3>
              <p className="t-small t-muted measure">For your team only. The suggested wording names no other supplier; do not pass their prices on.</p>
              {pack.negotiation.map((n) => (
                <details key={n.supplier} className="more">
                  <summary>{n.supplier} <span className="t-small t-muted">{n.points.length + n.clauses.length} {n.points.length + n.clauses.length === 1 ? "point" : "points"}</span></summary>
                  <ul className="list-plain">
                    {n.points.map((p) => (
                      <li key={p.category}>{p.ask}{p.above_display && <span className="t-small t-muted"> Above the lowest cited quote by {p.above_display}.</span>}
                        {p.source && <div className="t-small t-muted">{p.source}</div>}</li>
                    ))}
                    {n.clauses.map((c, i) => <li key={i}><strong>{c.label}:</strong> “{c.quote}”{c.question && <div className="t-small">{c.question}</div>}</li>)}
                  </ul>
                </details>
              ))}
            </div>
          )}
        </>
      )}
    </section>
  );
}
