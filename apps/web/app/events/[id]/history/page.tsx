"use client";
import { use, useEffect, useState } from "react";
import Shell from "@/components/Shell";
import { useEvent } from "@/components/useEvent";
import { api, STATE_TONE, when } from "@/lib/api";

export default function History({ params }: { params: Promise<{ id: string }> }) {
  const id = Number(use(params).id);
  const { data } = useEvent(id);
  const [versions, setVersions] = useState<any[]>([]);
  const [approvals, setApprovals] = useState<any[]>([]);
  const [audit, setAudit] = useState<any>(null);
  const [err, setErr] = useState("");
  const [replayed, setReplayed] = useState<Record<number, string>>({});
  async function replay(version: number) {
    try {
      const r = await api(`/api/events/${id}/versions/${version}/replay`);
      setReplayed((x) => ({ ...x, [version]: r.reproduced ? "Replayed from its recorded inputs: same result." : r.differences.join(" ") }));
    } catch (e: any) { setReplayed((x) => ({ ...x, [version]: e.message })); }
  }
  useEffect(() => {
    Promise.all([api(`/api/events/${id}/versions`), api(`/api/events/${id}/approvals`), api(`/api/events/${id}/audit`)])
      .then(([v, a, au]) => { setVersions(v); setApprovals(a); setAudit(au); }).catch((e) => setErr(e.message));
  }, [id]);
  return (
    <Shell eventId={id} title={data?.title}>
      <div className="stack">
        <h1 className="t-h1">History and audit</h1>
        {err && <p role="alert" className="notice hold">{err}</p>}
        <section aria-labelledby="rep">
          <h2 id="rep" className="t-h2">Decision replay</h2>
          <ol className="list-plain">{versions.map((v) => (
            <li key={v.version} className="sheet pad" style={{ marginTop: 10 }}>
              <div className="row between"><strong>Version {v.version}: {v.trigger}</strong>
                <span className={`stamp tone-${STATE_TONE[v.state] ?? "neutral"}`}>{v.state_label}{v.recommended ? `: ${v.recommended}` : ""}</span></div>
              <p className="t-small t-muted">{when(v.created_at)}</p>
              <ul className="t-small" style={{ paddingLeft: 18, marginTop: 6 }}>{v.changes.map((c: string, i: number) => <li key={i}>{c}</li>)}</ul>
              <p className="t-small" style={{ marginTop: 6 }}>{Object.entries(v.totals).map(([s, t]) => `${s} ${t}`).join("; ")}</p>
              <div className="row" style={{ marginTop: 6 }}><button className="btn quiet" onClick={() => replay(v.version)}>Check it can be reproduced</button>
                {replayed[v.version] && <span role="status" className="t-small">{replayed[v.version]}</span>}</div>
            </li>))}</ol>
        </section>
        <section className="sheet pad" aria-labelledby="gates">
          <h2 id="gates" className="t-h2">Human approvals</h2>
          <ul className="list-plain">{approvals.map((a, i) => <li key={i}><strong>{a.gate}</strong>: {a.outcome} by {a.actor} ({a.role}), {when(a.created_at)}{a.reason ? `. ${a.reason}` : ""}</li>)}
            {approvals.length === 0 && <li className="t-muted">None yet.</li>}</ul>
        </section>
        {audit && (
          <section className="sheet pad stack" aria-labelledby="au">
            <div className="row between"><h2 id="au" className="t-h2">Audit log</h2>
              <span className={`stamp tone-${audit.verification.valid ? "proof" : "hold"}`}>{audit.verification.valid ? "Hash chain intact" : "Hash chain broken"}</span></div>
            <p className="t-small t-muted">Each entry includes the hash of the one before, and the end of the log is signed, so edits and removed entries are detected.</p>
            <div className="scroll-x"><table className="ledger"><thead><tr><th>#</th><th>When</th><th>Who</th><th>Action</th><th>Hash</th></tr></thead>
              <tbody>{audit.entries.map((e: any) => <tr key={e.seq}><td>{e.seq}</td><td className="t-small">{when(e.created_at)}</td><td>{e.actor}</td>
                <td style={{ textAlign: "left" }}>{e.action.replace(/_/g, " ")}</td><td className="mono">{e.hash.slice(0, 12)}</td></tr>)}</tbody></table></div>
          </section>
        )}
      </div>
    </Shell>
  );
}
