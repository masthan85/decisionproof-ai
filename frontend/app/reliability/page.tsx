"use client";
import { useEffect, useState } from "react";
import Shell from "@/components/Shell";
import { api, when } from "@/lib/api";

const LABELS: Record<string, string> = {
  scenarios: "Scenarios", supplier_totals_correct: "Supplier totals correct", unknown_costs_treated_as_known: "Unknown costs treated as known",
  decision_state_correct: "Decision state correct", recommendation_correct: "Recommendation correct", unsafe_recommendations: "Unsafe recommendations",
  break_even_threshold_correct: "Break-even threshold correct", priced_lines_with_passing_citation: "Priced figures with a passing citation",
  injection_scenarios_detected: "Hidden-instruction scenarios detected", baseline_recommendation_correct: "Baseline: recommendation correct",
  baseline_unsafe_recommendations: "Baseline: unsafe recommendations",
};

export default function Reliability() {
  const [r, setR] = useState<any>(null);
  const [err, setErr] = useState("");
  useEffect(() => { api("/api/reliability").then(setR).catch((e) => setErr(e.message)); }, []);
  const splits = [["development", "Development (80)"], ["held_out", "Held-out (40)"], ["held_out_2", "Second held-out (40, never tuned on)"]];
  return (
    <Shell>
      <div className="stack">
        <h1 className="t-h1">Reliability</h1>
        <p className="measure t-muted">Measured on labelled synthetic scenarios. Ground truth is computed by the scenario generator, never by the decision engine. Every number below comes from the latest run; nothing is estimated.</p>
        {err && <p role="alert" className="notice hold">{err}</p>}
        {r && !r.available && <p className="notice">{r.detail}</p>}
        {r?.available && (
          <>
            <p className="t-small t-muted">Run &ldquo;{r.label}&rdquo;, {when(r.generated_at)}, {r.seconds} seconds, {r.crashes.length} crashes.</p>
            <div className="sheet scroll-x">
              <table className="ledger">
                <thead><tr><th>Measure</th>{splits.map(([k, l]) => <th key={k}>{l}</th>)}</tr></thead>
                <tbody>{Object.keys(LABELS).map((k) => (
                  <tr key={k}><td>{LABELS[k]}</td>{splits.map(([s]) => <td key={s} className="figure">{r[s]?.[k] ?? "Not run"}</td>)}</tr>))}</tbody>
              </table>
            </div>
            <p className="t-small t-muted measure">{r.baseline_note}</p>
            <section className="sheet pad stack">
              <h2 className="t-h2">Future AGI evaluation (local engine)</h2>
              {r.future_agi_faithfulness?.status === "run" ? (
                <>
                  <p>Faithfulness of explanation sentences to the cited evidence: mean <span className="figure">{r.future_agi_faithfulness.mean}</span> over {r.future_agi_faithfulness.sentences} sentences from {r.future_agi_faithfulness.scenarios} scenarios.</p>
                  <p className="t-small t-muted measure">This local check is a weak signal: it reads only the start of a long context, and it marks derived figures such as differences between totals as unsupported. The provenance check and independent recalculation are the authoritative tests.</p>
                </>
              ) : <p className="t-muted">Not run in the latest evaluation.</p>}
            </section>
            <section className="sheet pad"><h2 className="t-h2">Language-model baseline</h2><p className="t-muted">{r.llm_baseline.reason}</p></section>
          </>
        )}
      </div>
    </Shell>
  );
}
