"use client";
import { use, useEffect, useState } from "react";
import Shell from "@/components/Shell";
import { useEvent } from "@/components/useEvent";
import { api, when } from "@/lib/api";

export default function Traces({ params }: { params: Promise<{ id: string }> }) {
  const id = Number(use(params).id);
  const { data } = useEvent(id);
  const [spans, setSpans] = useState<any[]>([]);
  const [status, setStatus] = useState<any>(null);
  const [err, setErr] = useState("");
  useEffect(() => {
    api(`/api/traces?event_id=${id}&limit=400`).then(setSpans).catch((e) => setErr(e.message));
    api(`/api/settings/status`).then(setStatus).catch(() => {});
  }, [id]);
  const traces = spans.reduce<Record<string, any[]>>((m, s) => { (m[s.trace_id] ||= []).push(s); return m; }, {});
  return (
    <Shell eventId={id} title={data?.title}>
      <div className="stack">
        <h1 className="t-h1">Agent trace</h1>
        {status && (
          <p className={`notice ${status.future_agi_tracing.future_agi === "configured" ? "" : "caution"}`}>
            Future AGI export: {status.future_agi_tracing.future_agi.replace("_", " ")}. {status.future_agi_tracing.detail}
          </p>
        )}
        {err && <p role="alert" className="notice hold">{err}</p>}
        {Object.entries(traces).map(([tid, ss]) => {
          const sorted = [...ss].sort((a, b) => a.start.localeCompare(b.start));
          return (
            <section key={tid} className="sheet pad" aria-label={`Trace ${tid.slice(0, 8)}`}>
              <div className="row between"><strong>{sorted.find((s) => !s.parent_id)?.name ?? sorted[0].name}</strong><span className="t-small t-muted">{when(sorted[0].start)}, trace {tid.slice(0, 8)}</span></div>
              <div className="scroll-x"><table className="ledger t-small"><thead><tr><th>Step</th><th>Kind</th><th>Time (ms)</th><th>Status</th><th>Details</th></tr></thead>
                <tbody>{sorted.map((s) => (
                  <tr key={s.span_id}><td style={{ paddingLeft: s.parent_id ? 28 : 12 }}>{s.name}</td><td>{s.kind}</td><td>{s.duration_ms}</td>
                    <td className={s.status === "error" ? "unknown" : ""}>{s.status}</td>
                    <td style={{ textAlign: "left" }} className="mono">{Object.entries(s.attributes).filter(([k]) => !["fi.span.kind", "decisionproof.workflow_version"].includes(k))
                      .map(([k, v]) => `${k.replace("decisionproof.", "")}=${String(v).slice(0, 60)}`).join("  ")}</td></tr>))}</tbody></table></div>
            </section>
          );
        })}
        {spans.length === 0 && <p className="t-muted">No spans recorded for this event yet.</p>}
      </div>
    </Shell>
  );
}
