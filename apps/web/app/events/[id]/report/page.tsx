"use client";
import { use, useEffect, useState } from "react";
import Shell, { useUser } from "@/components/Shell";
import { useEvent } from "@/components/useEvent";
import { api, download, locator, STATE_TONE } from "@/lib/api";

export default function Report({ params }: { params: Promise<{ id: string }> }) {
  const id = Number(use(params).id);
  const { data, reload } = useEvent(id);
  const user = useUser();
  const [r, setR] = useState<any>(null);
  const [err, setErr] = useState("");
  const [reason, setReason] = useState("");
  const [choice, setChoice] = useState("");
  const load = () => api(`/api/events/${id}/report`).then(setR).catch((e) => setErr(e.message));
  useEffect(() => { load(); }, [id]);
  async function award(action: string) {
    setErr("");
    try {
      await api(`/api/events/${id}/award`, { method: "POST", json: { action, version: r.decision_version, supplier: action === "approve" ? r.recommended : choice || undefined, reason: reason || undefined } });
      await reload(); await load();
    } catch (e: any) { setErr(e.message); }
  }
  const approver = user?.role === "approver";
  const justified = r && ["verified_recommendation", "conditional_recommendation", "decision_sensitive"].includes(r.state);
  return (
    <Shell eventId={id} title={data?.title}>
      <div className="stack">
        <div className="row between"><h1 className="t-h1">Decision report</h1>
          {r && <button className="btn" onClick={() => download(`/api/events/${id}/report.md`, `DecisionProof-report-${id}.md`)}>Download report</button>}</div>
        {err && <p role="alert" className="notice hold">{err}</p>}
        {r && (
          <>
            {r.synthetic && <p className="t-small t-muted">Synthetic demonstration data.</p>}
            <section className={`sheet pad verdict tone-${STATE_TONE[r.state] ?? "neutral"}`}>
              <span className={`stamp tone-${STATE_TONE[r.state] ?? "neutral"}`}>{r.state_label}</span>
              <p className="t-h1" style={{ marginTop: 12 }}>{r.recommended ? `${r.recommended} at ${r.verified_total}` : "No supplier recommended"}</p>
              <p className="measure">{r.explanation}</p>
            </section>
            <section className="sheet pad stack" aria-labelledby="ap">
              <h2 id="ap" className="t-h2">Award approval</h2>
              {r.award?.stale && (
                <p className="notice caution"><strong>Stale approval.</strong> {r.award.by} approved version {r.award.decision_version}; the evidence has
                  changed since (now version {r.decision_version}). {approver ? "Review the current version below and approve again." : "The approver must approve again."}</p>
              )}
              {r.award && !r.award.stale ? (
                <p><strong>{r.award.outcome === "approve" || r.award.outcome === "approved" ? "Approved" : r.award.outcome === "override" ? "Overridden" : "Rejected"}:</strong> {r.award.supplier ?? "no supplier"}, by {r.award.by} ({r.award.role}) on decision version {r.award.decision_version}. {r.award.reason}</p>
              ) : approver ? (
                <>
                  <p className="measure t-muted">You are approving decision version {r.decision_version}. If the decision changes before you confirm, the approval is refused and you are shown the new version.</p>
                  <div className="row">
                    <button className="btn proof" disabled={!justified} onClick={() => award("approve")}>Approve award to {r.recommended ?? "the recommended supplier"}</button>
                  </div>
                  {!justified && <p className="notice caution t-small">There is no justified recommendation to approve. You can override with a recorded reason, or reject.</p>}
                  <div className="grid-2">
                    <label className="field"><span>Override: award to</span>
                      <select className="input" value={choice} onChange={(e) => setChoice(e.target.value)}><option value="">Choose a supplier</option>
                        {r.comparison.map((c: any) => <option key={c.supplier}>{c.supplier}</option>)}</select></label>
                    <label className="field"><span>Reason (at least 15 characters, recorded in the audit log)</span>
                      <input className="input" value={reason} onChange={(e) => setReason(e.target.value)} maxLength={2000} /></label>
                  </div>
                  <div className="row">
                    <button className="btn" disabled={!choice || reason.length < 15} onClick={() => award("override")}>Override and award</button>
                    <button className="btn danger" disabled={reason.length < 15} onClick={() => award("reject")}>Reject the recommendation</button>
                  </div>
                </>
              ) : <p className="t-muted">Waiting for the approver (Finance Director). Only the approver can award.</p>}
            </section>
            <div className="grid-2">
              <section className="sheet pad"><h2 className="t-h2">Comparison</h2>
                <table className="ledger"><tbody>{r.comparison.map((c: any) => <tr key={c.supplier}><td>{c.supplier}</td><td className="figure">{c.total}</td></tr>)}</tbody></table></section>
              <section className="sheet pad"><h2 className="t-h2">What would change it</h2>
                <ul className="list-plain">{[...r.conditions_that_change_it, ...r.headline_findings].map((x: string, i: number) => <li key={i}>{x}</li>)}
                  {r.conditions_that_change_it.length + r.headline_findings.length === 0 && <li>No open figure can change the recommendation.</li>}</ul></section>
            </div>
            {(r.missing_information.length > 0 || r.assumptions.length > 0 || r.risks.length > 0) && (
              <section className="sheet pad"><h2 className="t-h2">Gaps, assumptions and risks</h2>
                <ul className="list-plain">{[...r.missing_information.map((x: string) => "Missing: " + x), ...r.assumptions, ...r.risks].map((x: string, i: number) => <li key={i}>{x}</li>)}</ul></section>
            )}
            <section className="sheet pad"><h2 className="t-h2">Evidence register</h2>
              <div className="scroll-x"><table className="ledger"><thead><tr><th>Supplier</th><th>Cost</th><th>Source</th><th>Quote</th><th>Check</th></tr></thead>
                <tbody>{r.evidence.map((e: any, i: number) => <tr key={i}><td>{e.supplier}</td><td>{e.cost}</td><td className="t-small">{e.document}, {locator(e.location)}</td>
                  <td className="t-small" style={{ textAlign: "left" }}>{e.quote}</td><td>{e.gate === "passed" ? "Passed" : <span className="unknown">Failed</span>}</td></tr>)}</tbody></table></div></section>
          </>
        )}
      </div>
    </Shell>
  );
}
