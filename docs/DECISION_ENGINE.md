# Decision engine

The engine is deterministic Python. No language model computes, ranks or approves anything. All money is `Decimal`, rounded to the penny only for display; the independent checker repeats every total with `fractions.Fraction`.

## Pipeline

1. **Read** (`packages/evidence-engine/evidence_engine/readers.py`). Each document becomes spans of text with a locator: PDF page and bounding box, spreadsheet sheet and cell, Word paragraph or table row, CSV row, text line, or OCR line. Files are checked by extension and magic bytes, capped at 10 MB, and white or sub-2-point PDF text is marked as hidden.
2. **Extract** (`agents/extraction/extraction_agent/extract.py`). Rule-based extraction finds cost lines: category, amount, currency, basis (one-off, per month, per year, per term), and qualifiers such as estimated, subject to, optional or from. "Included" and "to be confirmed" are recorded as such. Hidden text is never used for prices.
   Each passage is read clause by clause. A clause counts as a firm price only when it states one price for one named cost with no qualifier. Wording rules live in `evidence_engine.language` and are shared with the gate: negations ("not included", "excluding", "charged separately"), ranges, unit rates ("per user"), conditions ("if", "subject to"), minimums and maximums, partial terms ("first year only", "from year 2"), open-ended extras ("plus expenses") and clauses with several prices make the cost unknown, with a note and a clarification. Conditional discounts are reported, never applied. Costs named after "excluding" are excluded. A pronoun clause ("it is included") refers to the previous clause's cost.
3. **Gate** (`agents/verification/verification_agent/guard.py`). For every extracted line the provenance gate re-opens the source at the cited locator and checks the quote is there and contains the amount (or the inclusion wording). A line that fails is replaced by an unknown. Instructions embedded in documents are recorded and ignored.
4. **Normalise** (`packages/financial-engine/financial_engine/normalise.py`). Each component is converted to the base currency at versioned demonstration rates and scaled over the contract term. Later document versions supersede earlier ones per category. Duplicates count once. Conflicting figures for one cost are marked as contradictory. Every required cost that no document states becomes an unknown.
5. **Decide** (`packages/decision-engine/decision_engine/decision.py`). See below.
6. **Challenge** (independent). Besides the second calculation path, the challenger re-reads every passage that a counted figure rests on, using its own word lists (deliberately separate from the extraction rules), and reports prices in the documents that no counted cost uses. Findings in the blocking set (uncited figure, unknown treated as zero, recalculation mismatch, criteria changed, inclusion challenged, qualified figure counted) move a recommendation to "Human review required", so it cannot be approved until resolved.
   Other checks (`agents/challenger/challenger_agent/challenge.py`): second calculation path, citation present and passed, unknown never zero, misleading headline prices, gaps that can and cannot change the result, contradictions, embedded instructions, criteria changed after approval, unsupported certification claims, unreadable documents, replies that go beyond the question asked.
7. **Clarify** (`agents/clarification/clarification_agent/clarify.py`). One question per supplier, only for gaps that can change the winner, ranked by how close the decision is.

## Decision rules (cost mode)

Let *known(s)* be a supplier's total of stated costs, and *complete(s)* whether every required cost is stated.

- **Break-even threshold.** For each incomplete supplier *s*, let *r* be the cheapest *complete* rival. If *known(r) − known(s) > 0*, *s* can still win, and the threshold is that gap: *s* beats *r* only if its missing costs total less than the gap; equal means a tie. If no rival is complete, the engine says no ranking is possible yet. (Before defect D-010 the rival could itself be incomplete, which made the "only if" statement untrue.)
- **Revisions.** Only a document that says it is a revision ("revised", "supersedes", "updated quotation") or a reply to a question supersedes earlier figures for the same cost. Any other later document is compared, so a disagreement becomes a contradiction.
- **States**, checked in this order:
  - *Conflicting evidence*: the leader or the cheapest complete supplier has contradictory figures.
  - *Insufficient evidence*: any gap can change the winner, or no supplier is complete.
  - *Human review required*: two complete suppliers tie exactly.
  - *Decision sensitive*: a rival's estimated figure, if lower, could overtake the winner.
  - *Conditional recommendation*: the winner's total rests on an assumption (an estimate, a currency conversion, a qualifier) or on a what-if value.
  - *Verified recommendation*: everything else. Every figure in the winner's total is cited and passed the gate, and no open gap can change the result.
  - *No eligible supplier*: every supplier fails a mandatory requirement.
  - *Approved* and *Rejected* are recorded by the approver on the event, not computed.
- **Headline findings.** For every pair where one supplier's headline licence price is lower but its full total is higher, the engine states both differences.

## Weighted mode

Optional multi-criteria scoring. Cost scores 10 × cheapest ÷ supplier total; other criteria use buyer-entered scores out of 10; weights are normalised to 1. Thresholds for unknown costs are found by bisection, and the engine reports the range of cost weight over which the leader stays first. Weighted results are always shown separately from the cost-only result.

## What-if

A judge or buyer can supply a value for any unknown (`Supplier D::migration`). The value is validated (finite, zero or more, at most 10¹²), used for that request only, never stored, and marked as an assumption. A result that depends on a what-if is never "Verified" (defect D-011).

## Not done by the engine

It does not read prose quality, judge technical fit or negotiate. Those stay with people, and the weighted mode only uses scores that people enter.

## When a recommendation is held

The engine does not name a verified winner when:

- the quoted tax bases differ (including and excluding VAT), some suppliers state one and others do not, or the VAT wording cannot be classified;
- a document from an eligible supplier could not be read and no readable copy with the same file name has replaced it;
- weighted scores tie;
- a missing quality score could change the winner (a missing score is unknown, not zero);
- in weighted scoring, any supplier's unknown cost could change who ranks first, even a supplier that cannot win;
- a score is not a number from 0 to 10;
- the leading supplier's eligibility is unclear;
- a supplier with an unknown charge would tie with the leader if that charge were zero;
- an eligible supplier's document states a price that the comparison does not account for, even if that supplier is not the leader;
- an amount is written in a form that cannot be read reliably, such as "€30.000", "£30 000" or "30,000 €";
- an eligible supplier's current document qualifies the offer anywhere: indexation, a figure that may change, a withdrawn or expired quotation, something not provided, or a price covering only part of the work or term.

The last three can also hold a sound quotation, for example one that states a subtotal or a buyer's budget. A person then checks it. The synthetic scenarios showed no such holds. In a check of 20 ordinary quotation sentences, each added to a clear quotation, three held the result: a VAT statement made by one supplier only, and two exclusions that carried no price. No measurement exists for real quotations.

Nothing is "Verified" before the criteria are approved. Whether a supplier meets the mandatory requirements is recorded by a person on the Supplier documents screen; until then the result says it compares cost only. Quality scores for the weighted method are entered with the criteria.

A price quoted for one contract length is not applied to another. "£150,000 for 36 months" or "over three years" is unknown over any other term, and a yearly or monthly rate agreed for a set period is unknown beyond it. A minimum contract length is not treated as a minimum price, but a recurring cost is unknown when the comparison is shorter than that minimum.

## Reproducing a decision

Each version stores the criteria, eligibility, exchange rates and a fingerprint of the engine code. The History screen, or `GET /api/events/{id}/versions/{version}/replay`, runs it again from those inputs and names any difference. A stored agent review is reapplied, not re-run. The optional `DP_MODEL_REVIEW` step is not replayed.
