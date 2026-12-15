"use client";
import { use } from "react";
import Shell from "@/components/Shell";
import { useEvent } from "@/components/useEvent";
import { locator } from "@/lib/api";

const SEV: Record<string, { label: string; tone: string }> = {
  critical: { label: "Blocks the decision", tone: "hold" }, major: { label: "Needs attention", tone: "hold" },
  minor: { label: "Worth noting", tone: "caution" }, info: { label: "Information", tone: "neutral" }, pass: { label: "Check passed", tone: "proof" },
};

export default function Challenge({ params }: { params: Promise<{ id: string }> }) {
  const id = Number(use(params).id);
  const { data, error } = useEvent(id);
  const a = data?.analysis;
  const order = ["critical", "major", "minor", "info", "pass"];
  return (
    <Shell eventId={id} title={data?.title}>
      <div className="stack">
        <h1 className="t-h1">Challenge and risks</h1>
        <p className="measure t-muted">A separate checker recalculates every total by a second method, confirms each figure is cited, and looks for unknowns counted as zero, misleading headline prices, contradictions and instructions hidden in documents. It does not ask a language model to mark its own work.</p>
        {error && <p role="alert" className="notice hold">{error}</p>}
        {a && (
          <>
            {a.injections.length > 0 && (
              <section className="sheet pad stack" aria-labelledby="inj">
                <h2 id="inj" className="t-h2">Instructions found inside supplier documents</h2>
                <ul className="list-plain">{a.injections.map((x, i) => (
                  <li key={i}><blockquote className="quote">{x.text}</blockquote>
                    <p className="t-small">{x.supplier}, {x.document}, {locator(x.locator)}{x.hidden ? ", hidden text (white or tiny)" : ""}. {x.action}</p></li>))}</ul>
              </section>
            )}
            <section className="sheet pad" aria-labelledby="ass">
              <h2 id="ass" className="t-h2">Assumptions and gaps by supplier</h2>
              <div className="scroll-x"><table className="ledger"><thead><tr><th>Supplier</th><th>Unknown costs</th><th>Assumptions</th></tr></thead>
                <tbody>{Object.entries(a.suppliers).map(([s, c]) => (
                  <tr key={s}><td>{s}</td><td>{c.unknowns.length ? <span className="unknown">{c.unknowns.join(", ")}</span> : "None"}</td>
                    <td style={{ textAlign: "left" }}>{c.assumptions.length ? <ul className="list-plain t-small">{c.assumptions.map((x, i) => <li key={i}>{x}</li>)}</ul> : "None"}</td></tr>))}</tbody></table></div>
            </section>
            <section className="sheet pad" aria-labelledby="th">
              <h2 id="th" className="t-h2">Sensitivity: every gap tested</h2>
              <ul className="list-plain">{a.decision.thresholds.map((t, i) => (
                <li key={i}><span className={`stamp tone-${t.can_change_winner ? "caution" : "proof"}`}>{t.can_change_winner ? "Can change the winner" : "Cannot change the winner"}</span>
                  <p style={{ marginTop: 6 }}>{t.explanation}</p></li>))}
                {a.decision.thresholds.length === 0 && <li>No unknown or estimated costs to test.</li>}</ul>
            </section>
            <section className="sheet pad" aria-labelledby="all">
              <h2 id="all" className="t-h2">Every check</h2>
              <ul className="list-plain">{[...a.findings].sort((x, y) => order.indexOf(x.severity) - order.indexOf(y.severity)).map((f, i) => (
                <li key={i}><span className={`stamp tone-${SEV[f.severity]?.tone ?? "neutral"}`}>{SEV[f.severity]?.label ?? f.severity}</span>
                  <p style={{ marginTop: 6 }}><strong>{f.title}.</strong> {f.detail}</p></li>))}</ul>
            </section>
          </>
        )}
      </div>
    </Shell>
  );
}
