# DecisionProof AI | Pricing and approval remediation

**Release status: private, further verification required.** Original revision a07a60c6. See [independent baseline review](readiness.md), [platform checks](platform.md), [competitor, research and licensing review](../RESEARCH_REVIEW.md) and [raw evidence](../../evaluations/review/). Only synthetic data was used.

## Buyer impact

A clause quoting £3,000 per office for three offices previously produced a verified £148,000 recommendation for D. The engine now multiplies the quoted rate by three. D costs £154,000, A costs £150,000 and A wins. Each of the six underspecified alternatives leaves D at £145,000 of known costs plus an open migration question. See mixed_before.txt and mixed_after.txt. These runs used the repository PDF, email, spreadsheet and Word samples, changing only the D migration paragraph in memory. The first reproduction before development used equivalent text documents. The mixed-format baseline was replayed later against the retained original code.

The £5,000 boundary remains a tie. Both document replacement and clarification paths were tested at £4,999.99, £5,000 and £5,000.01. Additional reviewer cases cover a leading multiplier, a following sentence, qualifications on the next line, incompatible units and estimates.

## What changed

- D-024. CostLine retains commercial amount, currency, category, status and evidence. PricingTerms adds the quoted rate, unit, quantity, source, billing frequency, stated contract duration, scope, inclusion, exclusion, bounds, tax and condition evidence. Unresolved qualifiers retain the original wording. A supported explicit singular rate and matching integer quantity can be extended. Unsupported dimensions require clarification. This is a constrained English grammar. Context across pages and table cells needs further validation.
- D-025. The challenger checks unit agreement against the cited words, separately recalculates amounts using fractions and the approved FX table, and blocks critical discrepancies. It still shares source extraction and rates. The optional semantic review can request evidence and veto a decision. It cannot set a price or approve an award.
- D-026. Award analysis requires firm prices. Budget analysis retains estimates for comparison with the previous benchmark. The manifest binds the decision to document digests, criteria version, approved and current fingerprints, and supplier roster. Uploads, criterion changes and new suppliers mark awards stale. Older snapshots require reanalysis. Event writes are serialised and replies rechecked. A human override is a separate audited action requiring a reason. Database and concurrency tests remain pending.
- D-027. Model review validates requested tools and exact citations. Timeouts, missing responses and unsupported findings hold the decision. Three calls may occur during a database write transaction. Measure lock latency before using with real workloads.
- D-028. Deletion now includes persisted event traces and reports filesystem errors. Audit records remain. Database rollback cannot restore deleted files. Trace masking defaults on unless configured otherwise. Event-scoped trace access and Tink document encryption were inspected statically only. Session role selection is for demonstration.
- D-029. The evidence drawer handles keyboard focus containment and restoration. Browser assertions were extended. Browser verification remains outstanding.
- D-030. The baseline consumes all documents, honours term length for frozen cases, and counts invalid responses separately. The scoring rules round to pence for the four supported currencies. Unknown model pricing is left unpriced.

## Results and limits

| Evidence | First result | Subsequent result |
|---|---|---|
| Seven independent defects | 7 incorrect verified choices | 6 abstentions and 1 correct award recommendation |
| Historic budget benchmark | 260/260 reproduced | 260/260, 772/772 supplier totals, 82/82 thresholds |
| Historic labels under firm-only award policy | Different estimate policy | 214/260 recommendations match, 585/772 totals and 46/82 thresholds match. No wrong positive recommendations in this run |
| Frozen 132 cases, 33 templates in four currencies | 72/132 comparable pre-fix, 12 incorrect of 26 verified. Initial unrounded diagnostic 54/132 | 116/132 first repair, 128/132 budget after refinement, 132/132 firm |
| Fresh 100 distinct clauses | 78/100, 2 incorrect of 14 verified, 5 missed abstentions | 100/100 after adapting the grammar. Unseen performance remains unknown |

The 260 historic labels allow estimates. The 46 differences under the award policy must remain visible. Do not combine budget and award results as one accuracy rate. Do not label tuned results as unseen. The fresh first run missed budget allowances, deposits, provisional and approximate charges. It also rejected several genuine lump sums and quantified services. We retained the original labels.

| Offline award metric | 132, tuned | 100, first run | 100, tuned |
|---|---:|---:|---:|
| Correct abstention | 88/88 | 55/60 | 60/60 |
| Price false positives | 0/88 | 6/60 | 0/60 |
| Price false negatives | 0/44 | 16/40 | 0/40 |
| Incorrect verified recommendations | 0/18 | 2/14 | 0/17 |
| Paired decision reversal | 44/44 | 24/40 | 40/40 |
| Relevant clarification targets | 92/92 | 54/70 | 60/60 |
| Citation plus correct total proxy | 44/44 | 24/30 | 40/40 |
| Recovery on newer clarification | 88/88 | 53/60 | 60/60 |
| Median / p95 engine milliseconds | 1.88 / 2.30 | 1.90 / 2.26 | 1.88 / 2.56 |
| Crashes | 0 | 0 | 0 |

Same-version replies left four conflicts open in the first 132-row harness. Newer document versions match how the app handles a reply. Both outputs are preserved. Z087 initially remained open because a training prerequisite was interpreted as a separate quotation. The last repair separates a conditional subject from a prerequisite without dropping a separately quoted charge.

Citation results are a proxy for the labelled migration price and a traceable passage. Independent semantic accuracy has not been measured. Clarification relevance checks supplier and category. Reversal uses paired runs. External tool failures, live recovery, provider costs and model latency remain unmeasured. Offline runs made no provider calls or charges. A local step recording is not a hosted trace.

## Running and reviewing

After installing dependencies from a clean checkout, use the repository virtual environment from the root.

```sh
make test
.venv/bin/python evaluations/scenarios.py
.venv/bin/python evaluations/run.py --faithfulness 0 --tag budget
.venv/bin/python evaluations/run.py --firm-only --faithfulness 0 --tag award
.venv/bin/python evaluations/blind_run.py --offline
.venv/bin/python evaluations/blind_run.py --offline --dataset audit100
.venv/bin/python evaluations/replay_local.py
```

The isolated review used source files retrieved through the GitHub connector. The engine ran with tracing disabled and the optional faithfulness import stubbed. The 32 adversarial and 28 engine cases were called directly via a local fixture adapter, not the full pytest environment. The new mixed-format tests exercised 32 combinations. Six mocked model tests passed. Python compilation passed. API integration, PostgreSQL/SQLite concurrency, clean install, Docker, browser layout, visual comparisons, live accessibility, independent dependency scans and hosted Future AGI checks are outstanding. See platform.md. A real buyer interview and timed end-to-end video are still needed.

For a consented synthetic demonstration, compare the same event with DP_MODEL_REVIEW unset and with DP_MODEL_REVIEW=1 plus a configured model. Inspect the selected tool, the two separate reviews, quoted findings and held decision. Prompts may share one provider. Confirm actual trace receipt using Future AGI. Only if authorised and within budget, run the model baseline with the configured credentials via `.venv/bin/python evaluations/llm_baseline.py --split audit100 --limit 100`. No key belongs in a commit or chat. Do not call the heuristic first-price baseline an LLM. Keep the project private until licence, privacy, verification and publication decisions are complete.
