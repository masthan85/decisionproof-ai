"use client";
import PurchaseSteps from "@/components/PurchaseSteps";
import { use, useEffect, useState } from "react";
import Shell, { useUser } from "@/components/Shell";
import { useEvent } from "@/components/useEvent";
import { api, download } from "@/lib/api";

const CATS = ["licence", "implementation", "support", "migration", "hosting", "training", "exit"];

export default function Setup({ params }: { params: Promise<{ id: string }> }) {
  const id = Number(use(params).id);
  const { data, error, reload } = useEvent(id);
  const user = useUser();
  const [crit, setCrit] = useState<any>(null);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");
  const [rfq, setRfq] = useState("");
  useEffect(() => { if (data) { setCrit(data.criteria); setRfq(data.rfq?.markdown ?? ""); } }, [data]);
  const buyer = user?.role === "buyer";
  async function run(fn: () => Promise<any>, ok: string) {
    setErr(""); setMsg("");
    try { await fn(); setMsg(ok); await reload(); } catch (e: any) { setErr(e.message); }
  }
  const weightSum = crit ? Object.values(crit.weights as Record<string, string>).reduce((s, v) => s + Number(v || 0), 0) : 0;
  return (
    <Shell eventId={id} title={data?.title}>
      {(error || err) && <p role="alert" className="notice hold">{error || err}</p>}
      {msg && <p role="status" className="notice">{msg}</p>}
      {data && crit && (
        <div className="stack">
          <h1 className="t-h1">Requirement and criteria</h1>
          {buyer && <PurchaseSteps data={data} page="setup" />}
          <section className="sheet pad stack">
            <h2 className="t-h2">What the buyer asked for</h2>
            <p className="measure">{data.requirement}</p>
            <h3 className="t-h3">Capabilities read from the request</h3>
            <ul className="list-plain">{(data.spec?.functional ?? []).map((f: any, i: number) => (
              <li key={i}>{f.text}{f.mandatory ? " (mandatory)" : ""}</li>))}</ul>
            <h3 className="t-h3">Questions the request leaves open</h3>
            <ul className="list-plain">{(data.spec?.questions ?? []).map((q: any, i: number) => <li key={i}>{q.question ?? String(q)}</li>)}</ul>
          </section>
          <section className="sheet pad stack" aria-labelledby="crit">
            <div className="row between">
              <h2 id="crit" className="t-h2">Evaluation criteria, version {data.criteria_version}</h2>
              {data.criteria_approved_by
                ? <span className="stamp tone-proof">Approved by {data.criteria_approved_by}, fingerprint {data.criteria_hash}</span>
                : <span className="stamp tone-caution">Not approved</span>}
            </div>
            <p className="t-small t-muted measure">Once approved, the criteria are fingerprinted. Supplier documents cannot change them, and any edit creates a new version that must be approved again.</p>
            <div className="grid-2">
              <label className="field"><span>Decision method</span>
                <select className="input" value={crit.mode} disabled={!buyer} onChange={(e) => setCrit({ ...crit, mode: e.target.value })}>
                  <option value="cost">Lowest complete, cited cost</option>
                  <option value="weighted">Weighted score (cost plus quality)</option>
                </select></label>
              <label className="field"><span>Contract term (months)</span>
                <input className="input" type="number" min={1} max={120} value={crit.term_months} disabled={!buyer}
                  onChange={(e) => setCrit({ ...crit, term_months: Number(e.target.value) })} /></label>
            </div>
            <fieldset>
              <legend className="t-h3">Costs every supplier must state</legend>
              <div className="row" style={{ marginTop: 6 }}>{CATS.map((c) => (
                <label key={c} className="row" style={{ gap: 6 }}>
                  <input type="checkbox" disabled={!buyer} checked={crit.required_cost_categories.includes(c)} onChange={(e) =>
                    setCrit({ ...crit, required_cost_categories: e.target.checked ? [...crit.required_cost_categories, c] : crit.required_cost_categories.filter((x: string) => x !== c) })} />
                  {c[0].toUpperCase() + c.slice(1)}
                </label>))}</div>
            </fieldset>
            {crit.mode === "weighted" && (
              <fieldset>
                <legend className="t-h3">Weights (total {weightSum}%)</legend>
                <div className="row" style={{ marginTop: 6 }}>{Object.entries(crit.weights).map(([k, v]) => (
                  <label key={k} className="field" style={{ width: 150 }}><span>{k.replace(/_/g, " ")}</span>
                    <input className="input" type="number" min={0} max={100} value={String(v)} disabled={!buyer}
                      onChange={(e) => setCrit({ ...crit, weights: { ...crit.weights, [k]: e.target.value } })} /></label>))}</div>
                {weightSum !== 100 && <p className="notice caution t-small">Weights add up to {weightSum}%. They are scaled to 100% when saved.</p>}
                {data.supplier_list.length === 0 && <p className="t-small t-muted">Add suppliers, then score each one here from 0 to 10.</p>}
                {data.supplier_list.map((s) => (
                  <div key={s.name} className="row" style={{ marginTop: 6 }}><strong style={{ width: 150 }}>{s.name}</strong>
                    {Object.keys(crit.weights).filter((k) => k !== "cost").map((k) => (
                      <label key={k} className="field" style={{ width: 150 }}><span>{k.replace(/_/g, " ")} score</span>
                        <input className="input" type="number" min={0} max={10} step="0.5" disabled={!buyer} aria-label={`${s.name} ${k.replace(/_/g, " ")} score`}
                          value={crit.scores?.[s.name]?.[k] ?? ""} onChange={(e) => {
                            const mine = { ...(crit.scores?.[s.name] ?? {}), [k]: e.target.value };
                            if (e.target.value === "") delete mine[k];
                            setCrit({ ...crit, scores: { ...(crit.scores ?? {}), [s.name]: mine } });
                          }} /></label>))}
                  </div>))}
              </fieldset>
            )}
            {buyer && (
              <div className="row">
                <button className="btn" onClick={() => run(() => api(`/api/events/${id}/criteria`, { method: "PUT", json: { criteria: crit } }), "Saved as a new criteria version. Approve it to use it.")}>Save changes</button>
                <button className="btn primary" disabled={!!data.criteria_approved_by} onClick={() => run(() => api(`/api/events/${id}/criteria/approve`, { method: "POST" }), "Criteria approved and fingerprinted.")}>Approve criteria</button>
              </div>
            )}
          </section>
          <section className="sheet pad stack" aria-labelledby="rfq">
            <div className="row between">
              <h2 id="rfq" className="t-h2">Request for quotation</h2>
              <span className={`stamp tone-${data.rfq_status === "approved" ? "proof" : "neutral"}`}>{data.rfq_status === "approved" ? "Approved" : data.rfq ? "Draft" : "Not generated"}</span>
            </div>
            {!data.rfq && <p className="t-muted">The request is drafted when the criteria are approved.</p>}
            {data.rfq && (
              <>
                <textarea className="input mono" rows={14} value={rfq} onChange={(e) => setRfq(e.target.value)} disabled={!buyer || data.rfq_status === "approved"}
                  aria-label="Request for quotation text" />
                <div className="row">
                  {buyer && data.rfq_status !== "approved" && <button className="btn primary" onClick={() => run(() => api(`/api/events/${id}/rfq/approve`, { method: "POST", json: { markdown: rfq } }), "Request approved. Nothing was sent: supplier messaging is a sandbox.")}>Approve request</button>}
                  <button className="btn" onClick={() => download(`/api/events/${id}/rfq.docx`, `RFQ-${id}.docx`)}>Download as Word</button>
                  <button className="btn" onClick={() => download(`/api/events/${id}/rfq.md`, `RFQ-${id}.md`)}>Download as Markdown</button>
                </div>
              </>
            )}
            {buyer && data.rfq_status === "approved" && <a className="btn primary" href={`/events/${id}/documents`}>Continue to supplier quotes</a>}
          </section>
        </div>
      )}
    </Shell>
  );
}
