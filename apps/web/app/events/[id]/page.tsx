"use client";
import PurchaseSteps from "@/components/PurchaseSteps";
import Link from "next/link";
import { use, useEffect, useMemo, useRef, useState } from "react";
import Shell, { useUser } from "@/components/Shell";
import EvidenceDrawer from "@/components/EvidenceDrawer";
import BreakEvenRail from "@decisionproof/ui/BreakEvenRail";
import CrossoverChart from "@decisionproof/ui/CrossoverChart";
import AgentActivity from "@/components/AgentActivity";
import Assurance from "@/components/Assurance";
import GuidedDemo from "@/components/GuidedDemo";
import { api, STATE_TONE, when } from "@/lib/api";
import { CATEGORY_ORDER, useEvent, type Analysis, type Component, type Decision, type SupplierCost, type Threshold } from "@/components/useEvent";

const SYMBOLS: Record<string, string> = { GBP: "£", USD: "$", EUR: "€", INR: "₹" };
const symbolOf = (a: Analysis) => SYMBOLS[a.base_currency ?? "GBP"] ?? `${a.base_currency} `;
const money = (v: number, symbol: string) => symbol + v.toLocaleString("en-GB", { maximumFractionDigits: 2 });

function Verdict({ d, version, when: at, hypothetical }: { d: Decision; version?: number; when?: string; hypothetical?: boolean }) {
  const tone = STATE_TONE[d.state] ?? "neutral";
  return (
    <section className={`sheet pad verdict tone-${tone}`} aria-live="polite" aria-labelledby={hypothetical?"scenario-state":"verdict"}>
      <div className="row between">
        <span className={`stamp tone-${tone}`} id={hypothetical?"scenario-state":"verdict"}>{d.state_label}</span>
        <span className="t-small t-muted">
          {hypothetical ? "What-if result, not evidence" : `Decision version ${version}${at ? `, ${when(at)}` : ""}`}
        </span>
      </div>
      <p className="t-h1" style={{ marginTop: 14 }}>
        {d.recommended ? `Recommend ${d.recommended}` : "No supplier can be recommended yet"}
      </p>
      <p className="measure" style={{ marginTop: 6 }}>{d.explanation}</p>
      <p className="t-small" style={{ marginTop: 10 }}><strong>Next:</strong> {d.next_action}</p>
    </section>
  );
}

/** The break-even rail: drag or type a value for the missing cost and watch the decision change. */
function BreakEven({ eventId, t, base, ask }: { eventId: number; t: Threshold; base: Analysis; ask: boolean }) {
  const threshold = Number(t.value);
  const max = Math.max(threshold * 2, 1000);
  const [text, setText] = useState("");
  const [result, setResult] = useState<{ decision: Decision; suppliers: Record<string, SupplierCost> } | null>(null);
  const [err, setErr] = useState("");
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const [curve, setCurve] = useState<any>(null);
  useEffect(() => {
    api(`/api/events/${eventId}/sensitivity`).then((r) => setCurve(r.curves.find((c: any) => c.supplier === t.supplier) ?? null)).catch(() => setCurve(null));
  }, [eventId, t.supplier, base.version]);
  const key = `${t.supplier}::${t.categories[0]}`;
  const symbol = symbolOf(base);
  const value = text === "" ? null : Number(text.replace(/[£$€₹,\s]/g, ""));

  useEffect(() => {
    if (timer.current) clearTimeout(timer.current);
    if (text === "") { setResult(null); setErr(""); return; }
    const raw = text.replace(/[£$€₹,\s]/g, "");
    if (!/^\d+(\.\d{1,2})?$/.test(raw)) { setErr(`Enter an amount${symbol === "£" ? " in pounds" : ""}, for example 7500 or 4999.99.`); setResult(null); return; }
    timer.current = setTimeout(async () => {
      try {
        setResult(await api(`/api/events/${eventId}/whatif`, { method: "POST", json: { overrides: { [key]: raw } } }));
        setErr("");
      } catch (e: any) { setErr(e.message); }
    }, 220);
  }, [text, eventId, key]);

  const label = t.labels.join(" and ").toLowerCase();
  const supplierTotal = result?.suppliers[t.supplier];
  const presets = [threshold - 0.01, threshold, threshold + 0.01, 7500, 3000].filter((v) => v >= 0 && v <= max);
  return (
    <section className="sheet pad stack" aria-labelledby="be">
      <div>
        <h2 id="be" className="t-h2">The figure that decides it: {t.supplier}&rsquo;s {label}</h2>
      </div>
      <BreakEvenRail threshold={threshold} max={max} value={value} thresholdLabel={`Break-even ${t.display}`}
        lowLabel={`${symbol}0: ${threshold === 0 ? "they tie" : `${t.supplier} wins`}`} highLabel={`${money(max, symbol)}: ${t.rival} wins`} />
      <div className="row" style={{ alignItems: "flex-end" }}>
        <label className="field" style={{ maxWidth: 240 }}>
          <span>Try a value for {t.supplier}&rsquo;s {label}</span>
          <input className="input figure" inputMode="decimal" value={text} placeholder="e.g. 7500" aria-describedby="be-note"
            onChange={(e) => setText(e.target.value)} />
        </label>
        <input type="range" min={0} max={max} step={50} value={value !== null && !Number.isNaN(value) ? Math.min(value, max) : 0}
          onChange={(e) => setText(e.target.value)} aria-label={`Slide to set ${t.supplier}'s ${label}`} style={{ flex: 1, minWidth: 160 }} />
      </div>
      <div className="row t-small">
        <span className="t-muted">Try:</span>
        {presets.map((p) => (
          <button key={p} className="btn" style={{ minHeight: 30, padding: "3px 10px" }} onClick={() => setText(p.toFixed(2).replace(/\.00$/, ""))}>{money(p, symbol)}</button>
        ))}
        {text && <button className="btn quiet" onClick={() => setText("")}>Clear</button>}
      </div>
      {curve && (
        <details className="more">
          <summary><h3 className="t-h3">Ranking crossover</h3></summary>
          <p className="t-small t-muted">Each point is the engine run again with that value. The lines cross at the break-even figure.</p>
          <CrossoverChart symbol={symbol} focus={t.supplier} threshold={Number(curve.threshold)} label={`${t.supplier}'s ${label}`}
            current={value !== null && !Number.isNaN(value) ? value : null}
            points={curve.series.map((p: any) => ({ value: Number(p.value), recommended: p.recommended,
              totals: Object.fromEntries(Object.entries(p.totals).map(([k, v]) => [k, Number(v)])) }))} />
        </details>
      )}
      <p id="be-note" className="t-small t-muted">A what-if value is not evidence. It is never saved and it can never make a recommendation &ldquo;verified&rdquo;.</p>
      {err && <p role="alert" className="notice hold t-small">{err}</p>}
      {result && (
        <div className="stack">
          <Verdict d={result.decision} hypothetical />
          {supplierTotal && <p className="t-small">{t.supplier} would total <span className="figure">{supplierTotal.display}</span>
            {" "}against {t.rival} at <span className="figure">{result.suppliers[t.rival]?.display}</span>.</p>}
        </div>
      )}
      {!result && !err && <p className="t-small t-muted">Base case: {base.decision.state_label.toLowerCase()} while {t.supplier}&rsquo;s {label} is unknown.</p>}
      {ask && <div className="row"><Link className="btn primary" href={`/events/${eventId}/clarifications`}>Review the question to {t.supplier}</Link></div>}
    </section>
  );
}

function Ledger({ a, onOpen }: { a: Analysis; onOpen: (s: string, c: Component | null) => void }) {
  const sups = a.decision.ranking.map((r) => r.supplier).concat(Object.keys(a.suppliers).filter((s) => !a.decision.ranking.some((r) => r.supplier === s)));
  const cats = CATEGORY_ORDER.filter((c) => sups.some((s) => a.suppliers[s]?.components[c]));
  const rec = a.decision.recommended;
  return (
    <section className="sheet" aria-labelledby="ledger">
      <div className="pad" style={{ paddingBottom: 0 }}>
        <h2 id="ledger" className="t-h2">Full cost over the contract term</h2>
        <p className="t-small t-muted">Select any figure to see the sentence, cell or paragraph it came from. Converted at {a.rates_version} rates{a.rates_version.startsWith("demo-") ? ", which are for demonstration only" : ""}.</p>
      </div>
      <div className="scroll-x">
        <table className="ledger" style={{ marginTop: 10 }}>
          <caption className="sr-only">Cost by category for each supplier</caption>
          <thead>
            <tr><th scope="col">Cost</th>{sups.map((s) => <th scope="col" key={s} className={s === rec ? "winner" : ""}>{s}</th>)}</tr>
          </thead>
          <tbody>
            {cats.map((c) => (
              <tr key={c}>
                <th scope="row" style={{ fontWeight: 500 }}>{a.suppliers[sups[0]]?.components[c]?.label ?? c}</th>
                {sups.map((s) => {
                  const comp = a.suppliers[s]?.components[c];
                  if (!comp) return <td key={s} className={s === rec ? "winner" : ""}><span className="t-muted">None</span></td>;
                  const cls = ["unknown", "excluded", "contradictory"].includes(comp.kind) ? "unknown" : comp.kind === "estimated" ? "estimated" : "";
                  const text = comp.kind === "unknown" ? "Unknown" : comp.kind === "contradictory" ? "Conflicting" : comp.display;
                  return (
                    <td key={s} className={s === rec ? "winner" : ""}>
                      <button className={`cell-btn figure ${cls}`} onClick={() => onOpen(s, comp)}
                        aria-label={`${s} ${comp.label}: ${text}. Show evidence`}>{text}</button>
                      {comp.kind === "estimated" && <div className="t-small estimated">estimate</div>}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
          <tfoot>
            <tr>
              <td>Total</td>
              {sups.map((s) => {
                const sc = a.suppliers[s];
                return <td key={s} className={`figure ${s === rec ? "winner" : ""}`}>{sc.display}{!sc.complete && <div className="unknown t-small">plus unknown</div>}</td>;
              })}
            </tr>
            <tr>
              <td className="t-small t-muted" style={{ fontWeight: 400 }}>Headline licence price</td>
              {sups.map((s) => <td key={s} className="t-small t-muted" style={{ fontWeight: 400 }}>
                {a.suppliers[s].headline ? money(Number(a.suppliers[s].headline), symbolOf(a)) : "None"}</td>)}
            </tr>
          </tfoot>
        </table>
      </div>
    </section>
  );
}

export default function Workspace({ params }: { params: Promise<{ id: string }> }) {
  const id = Number(use(params).id);
  const { data, error, reload } = useEvent(id);
  const user = useUser();
  const [open, setOpen] = useState<{ s: string; c: Component | null } | null>(null);
  const [busy, setBusy] = useState(false);
  const a = data?.analysis;
  const deciding = useMemo(() => a?.decision.thresholds.find((t) => t.can_change_winner && t.kind === "unknown" && t.value && !t.rival_uncertain), [a]);
  const blockers = a?.findings.filter((f) => ["critical", "major"].includes(f.severity)) ?? [];
  // headline price warnings have their own panel, so they are not repeated here
  const others = blockers.filter((f) => !a?.decision.headline_findings.includes(f.detail));

  async function analyse() {
    setBusy(true);
    try { await api(`/api/events/${id}/analyse`, { method: "POST" }); await reload(); } finally { setBusy(false); }
  }
  return (
    <Shell eventId={id} title={data?.title}>
      {error && <p role="alert" className="notice hold">{error}</p>}
      {data && (
        <div className="stack">
          <div className="row between">
            <div>
              <h1 className="t-h1">{data.title}</h1>
              {data.is_demo && <p className="t-small t-muted">Synthetic demonstration data. All organisations are fictional.</p>}
            </div>
            {user?.role === "buyer" && data.document_list.length > 0 && (
              <button className="btn" onClick={analyse} disabled={busy}>{busy ? "Analysing…" : "Analyse again"}</button>
            )}
          </div>
          {!data.is_demo && user?.role === "buyer" && <PurchaseSteps data={data} page="decision" />}
          {data.award?.stale && (
            <p className="notice caution"><strong>The approval is stale.</strong> New evidence changed the decision after {data.award.by} approved
              version {data.award.decision_version}. The award needs a fresh approval of the current version.</p>
          )}
          {data.award && !data.award.stale && (
            <p className="notice"><strong>Award {data.award.outcome}:</strong> {data.award.supplier} by {data.award.by} ({data.award.role}) on decision version {data.award.decision_version}.
              {data.award.reason ? ` Reason: ${data.award.reason}` : ""}</p>
          )}
          {!a && (
            <section className="sheet pad stack">
              <h2 className="t-h2">No analysis yet</h2>
              <p className="t-muted">Approve the criteria, then add supplier documents. The analysis runs when documents arrive.</p>
              <div className="row"><Link className="btn" href={`/events/${id}/setup`}>Review the criteria</Link>
                <Link className="btn" href={`/events/${id}/documents`}>Add supplier documents</Link></div>
            </section>
          )}
          {a && (
            <>
              {data.is_demo && user?.role === "buyer" && <GuidedDemo eventId={id} version={a.version} onChange={reload} />}
              <div className="decision-card">
                <Verdict d={a.decision} version={a.version} when={a.created_at} />
                {deciding && <BreakEven eventId={id} t={deciding} base={a} ask={!data.is_demo && user?.role === "buyer"} />}
              </div>
              {a.decision.state === "verified_recommendation" && (!data.award || data.award.stale) && (
                <div className="row"><Link className="btn primary" href={`/events/${id}/report`}>Report and approval</Link></div>
              )}
              {a.version > 1 && (
                <section className="sheet pad" aria-labelledby="chg">
                  <h2 id="chg" className="t-h2">What changed in version {a.version}</h2>
                  <p className="t-small t-muted">Trigger: {a.trigger}</p>
                  <ul className="list-plain">{a.changes.map((c, i) => <li key={i}>{c}</li>)}</ul>
                </section>
              )}
              {a.decision.headline_findings.length > 0 && (
                <section className="sheet pad price-note" aria-labelledby="hl">
                  <h2 id="hl" className="t-h2">Headline prices that mislead</h2>
                  <ul className="list-plain">
                    {a.decision.headline_findings.map((h, i) => <li key={i} className="measure">{h}</li>)}
                  </ul>
                </section>
              )}
              <Ledger a={a} onOpen={(s, c) => setOpen({ s, c })} />
              {user && user.role !== "supplier" && <Assurance id={id} version={a.version} />}
              <details className="sheet pad more">
                <summary>Checks and agent activity <span className="t-small t-muted">{blockers.length} flagged</span></summary>
                <div className="stack">
                  <section aria-labelledby="ch">
                    <h2 id="ch" className="t-h2">Independent challenge</h2>
                    <p className="t-small t-muted">{a.findings.length} checks recorded, {blockers.length} need attention.</p>
                    <ul className="list-plain">
                      {others.slice(0, 4).map((f, i) => <li key={i}><strong>{f.title}.</strong> {f.detail}</li>)}
                      {blockers.length === 0 && <li>No critical or major issues.</li>}
                    </ul>
                    <Link href={`/events/${id}/challenge`}>Review every check</Link>
                  </section>
                  <AgentActivity eventId={id} refreshKey={a.version} />
                </div>
              </details>
            </>
          )}
        </div>
      )}
      {open && a && (
        <EvidenceDrawer supplier={open.s} comp={open.c} onClose={() => setOpen(null)}
          lines={a.lines.filter((l) => l.supplier === open.s && (open.c ? open.c.line_ids.includes(l.id) : true))} />
      )}
    </Shell>
  );
}
