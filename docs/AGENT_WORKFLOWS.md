# Agent workflows

DecisionProof is a sequence of narrow agents, each a function with a clear input, output and stopping rule. People approve at four gates. Nothing is sent outside the system.

| Stage | Agent | Input | Output | Human gate |
| --- | --- | --- | --- | --- |
| 1. Requirement intake | `intake.draft_spec` | Buyer's own words | Capabilities quoted from the request, proposed non-functional needs with open questions, draft criteria | Buyer reviews |
| 2. Criteria | Buyer | Draft criteria | Versioned, fingerprinted criteria | **Criteria approval** |
| 3. RFQ | `rfq.build_rfq` | Approved criteria | 12-section request with a required cost breakdown ("a line left blank is treated as not stated, never as zero") | **RFQ approval** (nothing sent) |
| 4. Ingestion | Readers | Files | Passages with locators, hidden-text flags, read failures | |
| 5. Extraction and provenance | `extract_lines`, `provenance_gate` | Passages | Cost lines with evidence; lines that fail the gate become unknowns | |
| 6. Instruction screen | `screen_spans` | Passages | Embedded instructions recorded as findings, never obeyed | |
| 7. Normalisation and decision | `normalise`, `analyse` | Lines, criteria | Totals, unknowns, thresholds, state, explanation | |
| 8. Independent challenge | `challenge`, `reread` | Analysis and raw passages | Second calculation, its own reading of every visible sentence: unused prices, unreadable amounts, reservations; blocking findings stop approval | |
| 9. Clarification | `clarify.plan` | Thresholds | One question per supplier, only if the answer can change the winner, with the reason | **Clarification approval** per question |
| 10. Supplier reply | Sandbox inbox (or the labelled simulated reply in the demo) | Reply text | New document version scoped to the question; re-analysis; decision version with change list; an earlier approval marked stale. A reply that is not a firm price (a range, a condition) leaves the cost unknown and drafts a follow-up question | |
| 11. Award | Approver | Latest decision version | Approved, overridden (reason required) or rejected; stale versions refused | **Award approval** |

## Contract terms agent

Started by the buyer on the Supplier documents screen, outside the decision path. For each supplier, a model reads the visible passages of the latest documents and records liability caps, renewal, notice, termination, exit fees and price increases with one tool, `record_term`. Code refuses a quotation that is not in the cited passage, and drops a suggested question that names another supplier, compares offers or adds a figure. It changes no figure, state or winner, and sends nothing. At most four turns and 60 seconds for each supplier; an unfinished reading says so.

The checks prove the words are in the document, not that the heading is right or that every term was found. `evaluations/contract_terms.py` scores it on twelve clauses written with the agent. It has not yet been run with a real model.

## Assurance supervisor, stress test and negotiation points

Plain code on the decision screen ("Before you approve"), with no model. It changes nothing.

- **Supervisor:** lists whether the criteria are approved, the analysis is current, every counted figure is cited, no critical finding is open, each explanation sentence follows from the stored figures, requirements are recorded, replies are in, the decision replays and the audit log verifies. A model review and contract terms are shown as optional. The award gate enforces the required checks, as set out below.
- **Stress test:** the margin by which each complete rival would have to move to draw level, the exchange-rate movement that would do it where costs were converted, and the same evidence run over 12 to 60 months.
- **Negotiation points:** for the buyer's team, where a supplier is above the lowest cited quote or has a cost missing, with any contract terms read. The suggested wording names no other supplier.

Not added: a supplier due diligence agent. The app holds no financial, credit or reference data, so its judgements would have no evidence behind them.

### What blocks an award

| Condition | Approve | Override (reason required) | Reject |
|---|---|---|---|
| Criteria not approved, analysis out of date, or a newer decision version | Blocks | Blocks | Blocks |
| Audit log does not verify | Blocks | Blocks | Allowed |
| No justified recommendation, an uncited figure, a critical finding, an unsupported explanation, requirements not recorded, a supplier reply awaited, or a decision that cannot be replayed | Blocks | Allowed, and the failed checks are recorded with the decision | Allowed |
| Model review or contract terms not done | Allowed | Allowed | Allowed |

An estimated charge also blocks approval.

A supplier's requirements check, whether confirmed or ruled ineligible, is withdrawn when the supplier sends a new document or the mandatory requirements change. A reply to a clarification question does not withdraw it, because it answers that question only. Editing approved criteria also puts the request back to draft.

In the demonstration, the four invented suppliers have a requirements check recorded in advance, and the audit log says it is synthetic.

## Stopping rules

- The decision stops at "Insufficient evidence" while any missing figure could change the winner. It never fills a gap with zero or an average.
- Clarification stops when no open gap can change the winner. Gaps that cannot change it are reported as such, not asked about.
- A what-if never becomes evidence and never yields "Verified".

## Replay

Every analysis that changes the result is stored as a numbered decision version with its trigger ("Supplier responses received", "Supplier D answered a clarification") and a list of what changed. The History screen replays them in order next to the human approvals and the audit chain.
