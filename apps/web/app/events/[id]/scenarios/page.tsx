"use client";
import { use, useMemo, useState } from "react";
import Shell from "@/components/Shell";
import { useEvent } from "@/components/useEvent";
import { api, STATE_TONE } from "@/lib/api";

type Row = { name: string; values: Record<string, string> };

/** Scenario comparison: named sets of what-if values, compared side by side. Nothing is saved. */
export default function Scenarios({ params }: { params: Promise<{ id: string }> }) {
  const id = Number(use(params).id);
  const { data, error } = useEvent(id);
  const a = data?.analysis;
  const keys = useMemo(() => !a ? [] : Object.entries(a.suppliers).flatMap(([s, c]) =>
    c.unknowns.map((u) => ({ key: `${s}::${u}`, label: `${s}: ${c.components[u]?.label ?? u}` }))), [a]);
  const [rows, setRows] = useState<Row[]>([{ name: "Evidence only", values: {} }, { name: "Low estimate", values: {} }, { name: "High estimate", values: {} }]);
  const [result, setResult] = useState<any[] | null>(null);
  const [err, setErr] = useState("");
  async function compare() {
    setErr("");
    try {
      const scenarios = rows.map((r) => ({ name: r.name, overrides: Object.fromEntries(Object.entries(r.values).filter(([, v]) => v.trim() !== "")) }));
      setResult(await api(`/api/events/${id}/scenarios`, { method: "POST", json: { scenarios } }));
    } catch (e: any) { setErr(e.message); }
  }
  const sups = result ? Object.keys(result[0].totals) : [];
  return (
    <Shell eventId={id} title={data?.title}>
      <div className="stack">
        <h1 className="t-h1">Scenarios</h1>
        <p className="measure t-muted">Compare what the decision would be under different values for the costs nobody has stated yet. Scenarios are calculated by the same engine and are never saved; a scenario can never make a recommendation verified.</p>
        {(error || err) && <p role="alert" className="notice hold">{error || err}</p>}
        {a && keys.length === 0 && <p className="notice">Every cost is stated, so there is nothing to vary.</p>}
        {a && keys.length > 0 && (
          <section className="sheet pad stack">
            <div className="scroll-x">
              <table className="ledger">
                <thead><tr><th>Scenario</th>{keys.map((k) => <th key={k.key}>{k.label}</th>)}</tr></thead>
                <tbody>{rows.map((r, i) => (
                  <tr key={i}>
                    <td><input className="input" aria-label={`Scenario ${i + 1} name`} value={r.name} maxLength={60}
                      onChange={(e) => setRows(rows.map((x, j) => j === i ? { ...x, name: e.target.value } : x))} /></td>
                    {keys.map((k) => (
                      <td key={k.key}><input className="input figure" inputMode="decimal" placeholder="Unknown" aria-label={`${r.name}: ${k.label}`}
                        value={r.values[k.key] ?? ""} onChange={(e) => setRows(rows.map((x, j) => j === i ? { ...x, values: { ...x.values, [k.key]: e.target.value.replace(/[£,\s]/g, "") } } : x))} /></td>
                    ))}
                  </tr>))}</tbody>
              </table>
            </div>
            <div className="row">
              <button className="btn primary" onClick={compare}>Compare scenarios</button>
              {rows.length < 6 && <button className="btn" onClick={() => setRows([...rows, { name: `Scenario ${rows.length + 1}`, values: {} }])}>Add a scenario</button>}
            </div>
          </section>
        )}
        {result && (
          <section className="sheet scroll-x" aria-labelledby="res">
            <h2 id="res" className="t-h2 pad" style={{ paddingBottom: 0 }}>Results</h2>
            <table className="ledger">
              <thead><tr><th>Scenario</th><th>Outcome</th>{sups.map((s) => <th key={s}>{s}</th>)}</tr></thead>
              <tbody>{result.map((r) => (
                <tr key={r.name}>
                  <td>{r.name}</td>
                  <td style={{ textAlign: "left" }}><span className={`stamp tone-${STATE_TONE[r.state] ?? "neutral"}`}>{r.state_label}</span>
                    <div className="t-small" style={{ marginTop: 4 }}>{r.recommended ? `Recommend ${r.recommended}` : "No recommendation"}</div></td>
                  {sups.map((s) => <td key={s} className={`figure ${r.recommended === s ? "winner" : ""}`}>{r.totals[s]}</td>)}
                </tr>))}</tbody>
            </table>
          </section>
        )}
      </div>
    </Shell>
  );
}
