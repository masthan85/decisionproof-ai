# Product requirements

## Problem

Supplier quotes are not comparable as written. One quotes an all-in price, another a licence with services in an email, another leaves a cost "to be confirmed". Teams compare headline prices in spreadsheets, miss costs, and treat blanks as zero. When a general-purpose AI assistant is asked to compare quotes, it can state figures that are in no document and give a confident answer when the evidence does not support one.

## Users

- **Procurement manager (buyer):** runs the event, needs a defensible recommendation fast.
- **Finance director (approver):** signs off the award and needs to know what could still change it.
- **Auditor:** needs to reconstruct who decided what, on which evidence.
- **Supplier:** answers questions without seeing rivals' information.

## Must have (all built)

1. Requirement to criteria to RFQ, with approvals.
2. Ingestion of PDF, Excel, Word, CSV, text and email, with OCR fallback, keeping the location of every passage.
3. Cost extraction with a citation for every figure and a check that the citation is real.
4. Full-term normalisation across currencies and billing bases; revisions and duplicates handled.
5. Unknown costs kept unknown; never zero.
6. A decision state that refuses to recommend when evidence is insufficient, conflicting, tied or sensitive.
7. The break-even figure for every gap, and which gaps cannot change the result.
8. Cost-only and weighted decisions, kept separate.
9. Independent challenge without circular model self-checking.
10. Clarification only where it can change the winner, approved by the buyer, answered in a sandbox.
11. Decision versions with plain-English change lists; approval tied to a version.
12. Audit log, traces, reliability evidence.

## Success measures for the hackathon

Every demo figure derived live from documents; zero unknowns counted as zero and zero unsafe recommendations on the evaluation set; a judge can change the deciding figure and see the result change; traces and evaluations visible.

## Out of scope

Real supplier messaging, e-signature, contract drafting, supplier scoring from prose, negotiation, integration with procurement suites.
