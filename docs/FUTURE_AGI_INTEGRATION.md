# Future AGI integration

**Current status.** See [remediation results and outstanding verification](reviews/REMEDIATION.md). The original build report below predates the firm-only award policy and optional model investigation. Earlier test counts do not certify this revision.

| Capability | Status | Where |
| --- | --- | --- |
| traceAI / OpenTelemetry instrumentation of every workflow step | Implemented, runs locally | `apps/api/app/tracing.py`, spans in `workflow.py` and `llm.py` |
| Export of traces to Future AGI | Accepted by the collector on 23 December 2026 (44 spans, rule-only run); the owner confirmed the run appears in the dashboard | `fi_instrumentation.register(project_type=ProjectType.OBSERVE)` when `FI_API_KEY` and `FI_SECRET_KEY` are set |
| Local trace store and viewer | Implemented and tested | Agent trace screen, `GET /api/traces` |
| `ai-evaluation` faithfulness (local engine) | Implemented and run | `evaluations/run.py`; results in `evaluations/results/final.json` |
| Cloud evaluators | Not run | |

The first attempt with real keys failed: registration passed a project version name, which Future AGI refuses for an Observe project, so nothing could ever have been exported. The app carried on tracing locally and said so on the Settings screen. Fixed the same day, with a test.

## Span model

Span kinds follow Future AGI's conventions through the `fi.span.kind` attribute.

| Span | Kind | Records |
| --- | --- | --- |
| `agent.intake` | AGENT | Requirement turned into a draft specification |
| `gate.criteria_approval`, `gate.award` | GUARDRAIL | Who approved what, criteria fingerprint, decision version |
| `tool.read_document` | TOOL | File type, bytes, passages, read failures |
| `agent.analyse` | AGENT | Parent span of one analysis: trigger, state |
| `agent.extraction` | AGENT | One per document: passages, cost lines found |
| `guardrail.instruction_screen` | GUARDRAIL | One per document: instructions found, action |
| `guardrail.provenance_gate` | GUARDRAIL | Lines checked, gate failures |
| `tool.financial_normalisation` | TOOL | Term, base currency, unknown costs |
| `tool.decision_engine` | TOOL | Mode, state, thresholds that can change the winner, whether a what-if was used |
| `agent.challenger` | EVALUATOR | Findings, blocking findings |
| `agent.clarification` | AGENT | Questions, questions that can change the winner |
| `tool.sensitivity` | TOOL | Crossover curves calculated (nothing saved) |
| `gate.award_marked_stale` | GUARDRAIL | New evidence after an approval |
| `guardrail.model_output_rejected` | GUARDRAIL | Model wording rejected, with reason |
| `decision.changed` | CHAIN | Previous and new state when a decision version changes |
| `tool.receive_supplier_reply` | TOOL | Clarification answered in the sandbox inbox |
| `tool.what_if` | TOOL | Number of overrides (values are not stored) |
| `llm.*` | LLM | Model, tokens and estimated cost, only if a model is configured |

With `DP_AGENT=1` there are also `agent.investigate`, `llm.agent_turn` and `tool.<name>` spans. These have only been produced with a scripted stand-in for the model. The `agent.investigate` span records the brief given to the model and what was accepted from it (status, leads, concerns and draft questions), both masked when `MASK_TRACE_VALUES` is on.

Every span carries the workflow version, event id, latency and a status. Each step span wraps the actual work (they were empty markers before the independent review's finding 11). The local trace store records `export_configured`, meaning Future AGI export was set up when the span ended; it does not confirm delivery. Set `MASK_TRACE_VALUES=true` to replace supplier values with short hashes before export.

## How to verify with real keys (bonus criteria)

1. Follow the Future AGI steps in [SETUP.md](../SETUP.md).
2. In the project, find the `agent.analyse` trace for the first analysis and the one triggered by Supplier D's reply.
3. Run `python evaluations/run.py --tag with-keys` and attach the evaluation output.
4. Screenshot the trace and evaluation views for the submission. A rule-only export was accepted on 23 December 2026; model spans and cloud evaluations are still unverified.

## A fix found by our own evaluation

The bonus asks for a fix made because a Future AGI trace or eval showed a fault. There is none yet. D-009 was found by this repository's own scenario runner: the first held-out evaluation run showed five scenarios blocked because "covered within the subscription" was not read as included. Before the fix, such a cost appears in the product as unknown, and the decision falls to "Insufficient evidence". A first version of the fix changed extraction only, and the next evaluation run showed 24 inclusion lines failing the provenance gate, because the gate used its own, narrower wording list. Both now share one definition. The fix and the rerun are in `DEVELOPMENT_PROGRESS.md` and `EVALUATION_RESULTS.md`.
