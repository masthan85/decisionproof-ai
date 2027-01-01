"use client";
import ContractTerms from "@/components/ContractTerms";
import PurchaseSteps from "@/components/PurchaseSteps";
import { use, useState } from "react";
import Shell, { useUser } from "@/components/Shell";
import { useEvent } from "@/components/useEvent";
import { api, when } from "@/lib/api";

export default function Documents({ params }: { params: Promise<{ id: string }> }) {
  const id = Number(use(params).id);
  const { data, error, reload } = useEvent(id);
  const user = useUser();
  const [supplier, setSupplier] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState(""); const [err, setErr] = useState("");
  const [newSup, setNewSup] = useState("");
  async function upload(e: React.FormEvent) {
    e.preventDefault(); if (!file || !supplier) return;
    setBusy(true); setErr(""); setMsg("");
    const fd = new FormData(); fd.append("supplier", supplier); fd.append("file", file);
    try {
      const r = await api(`/api/events/${id}/documents`, { method: "POST", body: fd });
      setMsg(r.status === "unreadable" ? `Stored, but it could not be read: ${r.error}. Nothing from it will be used.` : "Document read. Run the analysis to update the decision.");
      await reload();
    } catch (e: any) { setErr(e.message); } finally { setBusy(false); }
  }
  async function analyse() {
    setBusy(true); try { await api(`/api/events/${id}/analyse`, { method: "POST" }); setMsg("Analysis updated."); await reload(); } catch (e: any) { setErr(e.message); } finally { setBusy(false); }
  }
  async function addSupplier(e: React.FormEvent) {
    e.preventDefault(); try { await api(`/api/events/${id}/suppliers`, { method: "POST", json: { name: newSup } }); setSupplier(newSup.trim()); setNewSup(""); await reload(); } catch (e: any) { setErr(e.message); }
  }
  async function confirm(name: string, eligibility: string) {
    const note = window.prompt(`What did you check for ${name}?`);
    if (!note) return;
    setErr(""); try { await api(`/api/events/${id}/suppliers/${encodeURIComponent(name)}/eligibility`, { method: "PUT", json: { eligibility, note } }); setMsg("Recorded."); await reload(); } catch (e: any) { setErr(e.message); }
  }
  const buyer = user?.role === "buyer";
  return (
    <Shell eventId={id} title={data?.title}>
      <div className="stack">
        <h1 className="t-h1">Supplier documents</h1>
        <p className="measure t-muted">Documents are treated as untrusted data. Instructions inside them are recorded and ignored; they cannot change the criteria, weights or approvals.</p>
        {(error || err) && <p role="alert" className="notice hold">{error || err}</p>}
        {msg && <p role="status" className="notice">{msg}</p>}
        {buyer && data && <PurchaseSteps data={data} page="documents" />}
        {buyer && (
          <form className="row" onSubmit={addSupplier}>
            <label className="field" style={{ maxWidth: 260 }}><span>Add a supplier</span><input className="input" value={newSup} onChange={(e) => setNewSup(e.target.value)} required maxLength={120} /></label>
            <button className="btn" style={{ alignSelf: "flex-end" }}>Add supplier</button>
          </form>
        )}
        {buyer && data && (
          <form className="sheet pad stack" onSubmit={upload}>
            <h2 className="t-h2">Add a document</h2>
            <div className="grid-2">
              <label className="field"><span>Supplier</span>
                <select className="input" value={supplier} onChange={(e) => setSupplier(e.target.value)} required>
                  <option value="">Choose a supplier</option>
                  {data.supplier_list.map((s) => <option key={s.name} value={s.name}>{s.name}{s.organisation ? ` (${s.organisation})` : ""}</option>)}
                </select></label>
              <label className="field"><span>File: PDF, Excel, Word, CSV, text, email or image, up to 10 MB</span>
                <input className="input" type="file" accept=".pdf,.xlsx,.docx,.csv,.txt,.eml,.md,.png,.jpg,.jpeg" onChange={(e) => setFile(e.target.files?.[0] ?? null)} required /></label>
            </div>
            <div className="row"><button className="btn primary" disabled={busy || !file || !supplier}>{busy ? "Reading…" : "Upload and read"}</button>
              <button type="button" className="btn" onClick={analyse} disabled={busy || !data.document_list.length}>Run the analysis</button>
              {data.analysis && <a className="btn" href={`/events/${id}`}>View comparison</a>}</div>
          </form>
        )}
        {data && data.supplier_list.length > 0 && (
          <section className="sheet pad stack" aria-labelledby="req">
            <h2 id="req" className="t-h2">Mandatory requirements</h2>
            <p className="t-small t-muted measure">DecisionProof compares cost. It does not read whether a supplier meets your requirements, so record what you have checked. Until then every result says it is a cost comparison only.</p>
            <div className="grid-2">{data.supplier_list.map((s) => (
              <label key={s.name} className="field"><span>{s.name}</span>
                <select className="input" aria-label={`${s.name} requirements`} disabled={!buyer} value={["confirmed", "ineligible", "unclear"].includes(s.eligibility) ? s.eligibility : "not_checked"} onChange={(e) => confirm(s.name, e.target.value)}>
                  <option value="not_checked">Not checked</option>
                  <option value="confirmed">Meets them</option>
                  <option value="unclear">Unclear</option>
                  <option value="ineligible">Does not meet them</option>
                </select></label>))}</div>
          </section>
        )}
        {data && <ContractTerms id={id} buyer={buyer} documents={data.document_list.length} />}
        {data && (
          <div className="sheet scroll-x">
            <table className="ledger">
              <thead><tr><th>Document</th><th>Supplier</th><th>Version</th><th>How it arrived</th><th>Read</th><th>Received</th></tr></thead>
              <tbody>{data.document_list.map((d) => (
                <tr key={d.id}>
                  <td>{d.name}{d.warnings?.length > 0 && <div className="t-small estimated">{d.warnings.join(" ")}</div>}</td>
                  <td>{d.supplier}</td><td>{d.version}</td>
                  <td>{d.source === "sandbox_reply" ? "Clarification reply" : "Upload"}</td>
                  <td>{d.status === "processed" ? `${d.spans} passages` : <span className="unknown">Unreadable: {d.error}</span>}</td>
                  <td className="t-muted">{when(d.created_at)}</td>
                </tr>))}
                {data.document_list.length === 0 && <tr><td colSpan={6} className="t-muted">No documents yet.</td></tr>}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </Shell>
  );
}
