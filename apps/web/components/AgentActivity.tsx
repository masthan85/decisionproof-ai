"use client";
import { useEffect, useState } from "react";
import { api, when } from "@/lib/api";

const NAMES: Record<string, string> = {
  "agent.analyse": "Analysis run", "agent.extraction": "Extraction agent read a document",
  "guardrail.instruction_screen": "Screened for embedded instructions", "guardrail.provenance_gate": "Checked every figure against its source",
  "tool.financial_normalisation": "Normalised costs over the term", "tool.decision_engine": "Decision engine ranked suppliers",
  "agent.challenger": "Challenger re-read the evidence", "agent.clarification": "Clarification agent planned questions",
  "decision.changed": "Decision changed", "tool.read_document": "Document received", "tool.receive_supplier_reply": "Supplier reply received",
  "gate.award": "Approval recorded", "gate.award_marked_stale": "Approval marked stale", "gate.criteria_approval": "Criteria approved",
  "tool.what_if": "What-if calculated (not saved)", "tool.sensitivity": "Sensitivity curve calculated (not saved)",
  "guardrail.model_output_rejected": "Model wording rejected", "agent.intake": "Requirement read",
};
const SHOW = ["decisionproof.document", "decisionproof.cost_lines", "decisionproof.instructions_found", "decisionproof.gate_failures",
  "decisionproof.unknown_costs", "decisionproof.state", "decisionproof.findings_blocking", "decisionproof.questions_that_can_change_winner",
  "decisionproof.from_state", "decisionproof.to_state", "decisionproof.trigger"];

/** Live view of what the agents and tools just did, from the trace store. */
export default function AgentActivity({ eventId, refreshKey }: { eventId: number; refreshKey: number }) {
  const [spans, setSpans] = useState<any[]>([]);
  useEffect(() => {
    api(`/api/traces?event_id=${eventId}&limit=60`).then(setSpans).catch(() => setSpans([]));
  }, [eventId, refreshKey]);
  const run = spans.find((s) => s.name === "agent.analyse");
  const steps = run ? spans.filter((s) => s.trace_id === run.trace_id).sort((a, b) => a.start.localeCompare(b.start)) : [];
  return (
    <section className="sheet pad" aria-labelledby="act">
      <div className="row between">
        <h2 id="act" className="t-h2">What the agents did in the last analysis</h2>
        {run && <span className="t-small t-muted">{when(run.start)}, {steps.length} steps, {Math.round(run.duration_ms)} ms</span>}
      </div>
      {!run && <p className="t-muted">No analysis has run yet.</p>}
      <ol className="list-plain t-small">
        {steps.map((s) => (
          <li key={s.span_id} className="row between" style={{ alignItems: "flex-start" }}>
            <span><strong>{NAMES[s.name] ?? s.name}</strong>{" "}
              <span className="t-muted">{SHOW.filter((k) => s.attributes[k] !== undefined)
                .map((k) => `${k.replace("decisionproof.", "").replace(/_/g, " ")}: ${s.attributes[k]}`).join("; ")}</span></span>
            <span className={s.status === "error" ? "unknown" : "t-muted"}>{s.duration_ms} ms</span>
          </li>))}
      </ol>
      <p className="t-small t-muted">Recorded with OpenTelemetry. Full detail on the Agent trace screen.</p>
    </section>
  );
}
