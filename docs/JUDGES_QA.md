# Judges' questions and answers

1. **Is the demo hardcoded?** No. The results come from the five files in `demo-data/suppliers`, read by the same code a real upload uses. Type any value on the break-even rail, or upload a changed file, and the result changes. Tests check the totals are derived from the documents.
2. **Where is the AI?** In reading messy documents into cited cost lines, deciding what is missing, planning which question is worth asking, and challenging the result. The judgement calls a model is bad at (arithmetic, ranking, approval) are deliberately deterministic.
3. **So it doesn't use an LLM?** The decision path does not need one, which is how it avoids hallucination. An optional model rewords questions; an adapter for proposing extra lines exists but is not enabled in this build.
4. **How does it avoid hallucination?** Every figure must be found at its cited location before it counts; unknowns are never zero; the product refuses to recommend when evidence is missing or conflicting; a second calculation path checks every total; documents cannot change rules.
5. **What if a supplier hides instructions?** Hidden and visible instructions are detected, recorded and ignored. Evaluation: 40 of 40 scenarios with embedded instructions detected, and none changed an outcome.
6. **What if the supplier's reply changes other prices?** Only the cost that was asked about is updated; anything else is reported as going beyond the question and needs a revised quote.
7. **How accurate is it?** On the clean first run of the second held-out set: 40/40 states, 40/40 recommendations, 118/118 totals, 8/10 thresholds (the two misses led to a fix). These are synthetic scenarios; real documents need a pilot.
8. **Why should I trust your evaluation?** Ground truth is computed by the scenario generator, not the engine; run 1 results before any change are kept; every later change is disclosed.
9. **What did Future AGI add?** Tracing of every step (spans per agent, tool and guardrail) and the faithfulness evaluator. Export to the Future AGI cloud is implemented but unverified without keys; we say so in the product.
10. **What did the evaluation find?** The first held-out run blocked five scenarios because "covered within the subscription" was not read as included. Fixed, rerun, 40/40. The threshold check found a wrong "only if" statement when the rival was itself incomplete. Fixed.
11. **What about scanned PDFs?** Tesseract OCR runs page by page when a PDF has no text layer. It is implemented but not in the test suite.
12. **Different currencies?** GBP, USD, EUR and INR at versioned demonstration rates, shown on every screen; a winner priced in another currency is "conditional" on the rate.
13. **Can someone game the approval?** The approver must name the current decision version; stale approvals are refused, a second award is refused, overrides need a written reason, and the audit chain detects edits.
14. **Multi-tenant?** Every query is scoped to the user's workspace; another organisation gets 404. Tested.
15. **Why not LangGraph?** The workflow is linear with human gates stored in the database, so a graph runtime adds little. The steps are typed functions that could be wrapped as graph nodes.
16. **Weighted scoring?** Supported, kept separate from the cost-only answer, with the range of cost weight over which the leader stays first.
17. **Who pays?** Mid-market procurement and finance teams running a few dozen sourcing events a year without a large suite; priced per event or per seat. This is a hypothesis, not validated with customers.
18. **Biggest risk?** Real documents are messier than synthetic ones. The product fails safe (unknown, not zero), but extraction coverage needs real pilots.
19. **What was built during the hackathon?** All code, tests, evaluation and documentation. Idea research and clickable mock screens came first.
20. **What is next?** Real-document pilot, identity provider sign-in, Future AGI cloud evaluations with keys, a language-model baseline comparison, and contract-length documents.
