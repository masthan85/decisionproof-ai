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

## Stopping rules

- The decision stops at "Insufficient evidence" while any missing figure could change the winner. It never fills a gap with zero or an average.
- Clarification stops when no open gap can change the winner. Gaps that cannot change it are reported as such, not asked about.
- A what-if never becomes evidence and never yields "Verified".

## Replay

Every analysis that changes the result is stored as a numbered decision version with its trigger ("Supplier responses received", "Supplier D answered a clarification") and a list of what changed. The History screen replays them in order next to the human approvals and the audit chain.
