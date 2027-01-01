"use client";
import { useCallback, useEffect, useState } from "react";
import { api, when } from "@/lib/api";

type Term = { kind: string; label: string; quote: string; document: string; locator: string; question: string };
type View = {
  available: boolean; stale: boolean;
  review: null | { created_by: string; created_at: string; suppliers: { supplier: string; status: string; not_read?: string[]; terms: Term[] }[] };
};

export default function ContractTerms({ id, buyer, documents }: { id: number; buyer: boolean; documents: number }) {
  const [view, setView] = useState<View | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const load = useCallback(() => api<View>(`/api/events/${id}/terms`).then(setView).catch((e) => setError(e.message)), [id]);
  useEffect(() => { load(); }, [load, documents]);

  async function read() {
    setBusy(true); setError("");
    try { setView(await api<View>(`/api/events/${id}/terms`, { method: "POST" })); }
    catch (e: any) { setError(e.message); }
    finally { setBusy(false); }
  }

  if (!view) return error ? <p role="alert" className="notice hold">{error}</p> : null;
  return (
    <section className="sheet pad stack" aria-labelledby="terms">
      <h2 id="terms" className="t-h2">Contract terms</h2>
      <p className="t-small t-muted measure">A model looks for liability, renewal, notice, termination, exit fees and price increases. Each quotation is checked against the document, but the heading is the model's reading and it can miss terms. Nothing here changes a total or the recommendation.</p>
      {!view.available && <p className="t-small">Not switched on. It needs a Claude API key on the server.</p>}
      {error && <p role="alert" className="notice hold">{error}</p>}
      {view.stale && <p className="notice hold">The documents have changed since these terms were read.</p>}
      {buyer && view.available && (
        <div className="row"><button className="btn" onClick={read} disabled={busy || !documents}>{busy ? "Reading…" : view.review ? "Read again" : "Read contract terms"}</button></div>
      )}
      {view.review && <p className="t-small t-muted">Read {when(view.review.created_at)} for {view.review.created_by}.</p>}
      {view.review?.suppliers.map((s) => (
        <div key={s.supplier} className="stack">
          <h3 className="t-h3">{s.supplier}</h3>
          {s.status === "incomplete" && <p className="notice hold">The reading did not finish. There may be more terms than those shown.</p>}
          {s.status === "not_reviewed" && <p className="notice hold">Not reviewed: there was no readable document.</p>}
          {s.status === "partial" && <p className="notice hold">Only part of the material was read. There may be more terms.</p>}
          {!!s.not_read?.length && <p className="t-small">Not read: {s.not_read.join(", ")}.</p>}
          {s.status === "completed" && s.terms.length === 0 && <p className="t-small t-muted">None found. That does not show there are none.</p>}
          {s.terms.map((t, i) => (
            <div key={i}>
              <p><strong>{t.label}:</strong> “{t.quote}”</p>
              <p className="t-small t-muted">{t.document}, {t.locator}</p>
              {t.question && <p className="t-small">Question you could ask (not sent): {t.question}</p>}
            </div>
          ))}
        </div>
      ))}
    </section>
  );
}
