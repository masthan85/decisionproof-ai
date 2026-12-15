"use client";
import { use, useEffect, useState } from "react";
import Shell, { useUser } from "@/components/Shell";
import { useEvent } from "@/components/useEvent";
import { api, when } from "@/lib/api";

type C = { id: number; supplier: string; question: string; status: string; detail: any; approved_by: string | null; response: string | null; updated_at: string };
const STATUS: Record<string, string> = { draft: "Waiting for your approval", sent: "Sent, awaiting reply", answered: "Answered", rejected: "Not sent", withdrawn: "No longer needed" };

export default function Clarifications({ params }: { params: Promise<{ id: string }> }) {
  const id = Number(use(params).id);
  const { data, reload } = useEvent(id);
  const user = useUser();
  const [items, setItems] = useState<C[]>([]);
  const [edit, setEdit] = useState<Record<number, string>>({});
  const [err, setErr] = useState("");
  const load = () => api<C[]>(`/api/events/${id}/clarifications`).then(setItems).catch((e) => setErr(e.message));
  useEffect(() => { load(); }, [id]);
  async function act(c: C, action: string) {
    setErr("");
    try { await api(`/api/clarifications/${c.id}`, { method: "POST", json: { action, text: edit[c.id] } }); await load(); await reload(); } catch (e: any) { setErr(e.message); }
  }
  const buyer = user?.role === "buyer";
  return (
    <Shell eventId={id} title={data?.title}>
      <div className="stack">
        <h1 className="t-h1">Clarifications</h1>
        <p className="measure t-muted">DecisionProof only drafts a question when the answer could change the winner, and says why. You approve each one before it goes to the supplier&rsquo;s sandbox inbox. Nothing leaves this system.</p>
        {err && <p role="alert" className="notice hold">{err}</p>}
        {items.length === 0 && <p className="t-muted">No questions are needed: no missing figure can change the decision.</p>}
        {items.map((c) => (
          <section key={c.id} className="sheet pad stack" aria-label={`Question to ${c.supplier}`}>
            <div className="row between"><h2 className="t-h2">To {c.supplier}</h2>
              <span className={`stamp tone-${c.status === "answered" ? "proof" : c.status === "draft" ? "caution" : "neutral"}`}>{STATUS[c.status] ?? c.status}</span></div>
            {c.detail && (
              <dl className="t-small" style={{ display: "grid", gridTemplateColumns: "max-content 1fr", gap: "4px 14px" }}>
                <dt className="t-muted">Missing</dt><dd>{(c.detail.missing ?? c.detail.categories ?? []).join?.(", ") || String(c.detail.missing ?? "")}</dd>
                <dt className="t-muted">Why it matters</dt><dd>{c.detail.why}</dd>
                <dt className="t-muted">Who must answer</dt><dd>{c.supplier}</dd>
                {c.detail.decision_at_stake && <><dt className="t-muted">Decision at stake</dt><dd>{c.detail.decision_at_stake}</dd></>}
                {c.detail.threshold_display && <><dt className="t-muted">Threshold</dt><dd className="figure">{c.detail.threshold_display}</dd></>}
                {c.detail.wording && <><dt className="t-muted">Wording</dt><dd>{c.detail.wording === "template" ? "Standard template" : c.detail.wording}</dd></>}
              </dl>
            )}
            {c.status === "draft" && buyer ? (
              <label className="field"><span>Question (you can edit it before approving)</span>
                <textarea className="input" rows={3} value={edit[c.id] ?? c.question} onChange={(e) => setEdit({ ...edit, [c.id]: e.target.value })} /></label>
            ) : <blockquote className="quote">{c.question}</blockquote>}
            {c.response && <p><strong>Reply:</strong> {c.response}</p>}
            <p className="t-small t-muted">Updated {when(c.updated_at)}{c.approved_by ? `, approved by ${c.approved_by}` : ""}</p>
            {c.status === "draft" && buyer && (
              <div className="row">
                <button className="btn primary" onClick={() => act(c, edit[c.id] ? "edit" : "approve")}>Approve and send to the sandbox inbox</button>
                <button className="btn danger" onClick={() => act(c, "reject")}>Don&rsquo;t send</button>
              </div>
            )}
          </section>
        ))}
      </div>
    </Shell>
  );
}
