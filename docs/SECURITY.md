# Security

This document separates controls that are **implemented and tested** from **recommendations** for a production deployment. DecisionProof holds no certification and makes no claim of regulatory compliance.

## Threat model in brief

Supplier documents are written by parties who benefit from a favourable decision. The main risks are: a document steering the outcome (prompt injection, hidden text, misleading layout); a figure being invented or misread; a decision being approved by the wrong person or on stale data; one organisation seeing another's data; and tampering with the record afterwards.

## Implemented and tested

| Control | How | Test |
| --- | --- | --- |
| No model in the decision path | Extraction, arithmetic, ranking and states are deterministic code | Engine tests; LLM disabled in tests |
| Documents cannot change rules | Criteria are fingerprinted on approval; document text is only parsed for prices; embedded instructions are recorded and ignored | `test_injection_detected_and_ignored`, `test_misleading_instruction_in_visible_text`, `test_criteria_change_after_approval_is_flagged` |
| Hidden text | White or sub-2-point text in PDF; hidden, white or tiny runs in Word; hidden rows, columns, sheets and invisible fonts in Excel are marked hidden and never priced | `test_hidden_text_is_marked`, `test_hidden_word_and_excel_text_is_not_priced` |
| Fail-safe extraction | Negations, ranges, unit rates, conditions, minimums, partial terms, unpriced exclusions and several prices in one clause make the cost unknown and trigger a question; conditional discounts are never applied | 32 adversarial tests from the independent review |
| Provenance gate | The cited quote must be at the cited location and contain the amount (or a plain inclusion statement). This proves the figure is in that passage, not that it was read correctly; the challenger below covers that | Engine tests |
| Independent challenger | Reads every visible sentence of each supplier's current documents: a price the comparison does not account for, an amount in an ambiguous format, or wording that qualifies the offer holds the result. Pattern-based, so unfamiliar wording can still pass | `test_a_price_outside_the_total_holds_the_winner`, `test_a_reservation_holds_the_winner` |
| Revisions | Only a document that says it is a revision, or a reply to a question, supersedes earlier figures; otherwise a disagreement is a contradiction | `test_conflicting_later_brochure_does_not_silently_win` |
| Clarification replies are scoped | A reply may only answer the cost that was asked about | `test_reply_cannot_change_other_prices` |
| Sessions (not authentication) | **Demonstration sign-in only:** anyone allowed to use it can choose a synthetic person in the demo workspace. By default it answers only requests from the same computer; `DEMO_SIGN_IN=true` opens it and `false` switches it off. Local accounts are slowed after five wrong passwords in a minute (held in memory, per process). Sessions are random 256-bit bearer tokens stored as SHA-256 hashes with a 12-hour expiry. Real authentication (an identity provider) is a recommendation, not implemented | `test_demo_sign_in_defaults_to_this_computer_only`, `test_repeated_wrong_passwords_are_slowed` |
| Role checks | Buyer, approver, auditor, supplier; checked on every route | `test_auditor_is_read_only`, award and inbox tests |
| Workspace isolation | Event, document, trace and report lookups are scoped to the user's workspace; absent and forbidden both return 404. Traces without an event are never listed (fixed after the independent review) | `test_workspace_isolation`, `test_supplier_cannot_read_event` |
| Supplier data minimisation | Supplier inbox returns the question only, never thresholds or rivals | `test_full_demo_flow` |
| Award integrity | Approver only; must name the current decision version (409 if stale); claimed atomically so concurrent approvals cannot both succeed; override and rejection need a reason; new evidence marks an earlier approval stale | `test_concurrent_awards_only_one_succeeds`, `test_award_goes_stale_when_evidence_changes` |
| Model output checks | If a model is configured, its rewording of a question is rejected when it adds or drops figures or contains instruction-like text | `test_unsupported_model_output_rejected` |
| Encryption at rest (documents) | Uploaded files sealed with Google Tink AEAD (AES-256-GCM), associated data binding workspace, event and content hash. In development a local keyset is created with owner-only permissions; production must supply a KMS-protected keyset | `test_documents_encrypted_at_rest` |
| Deletion | A buyer can delete an event's documents (files and rows), analyses and approvals; the audit chain keeps a deletion record | `test_delete_event_removes_files_and_keeps_audit` |
| Upload validation | Extension allow-list, magic-byte check, 10 MB limit, limits on unpacked size, pages and passages, filename sanitised, stored under a hash prefix. Parsing runs off the request loop | `test_upload_validation`, `test_oversized_archives_are_refused` |
| Input validation | Pydantic models with length limits; what-if values finite, zero or more, at most 10¹² | `test_whatif_validation_and_no_persistence` |
| Tamper-evident audit | Hash-chained entries per event and a keyed signature over the end of each chain, so edits and removed entries are detected. The key is `AUDIT_KEY` or a local file; whoever holds both the key and the database can still rewrite the log, and restoring an older copy of both is not detected | `test_audit_tamper_detected`, `test_removed_audit_entries_are_detected`, `test_removing_the_whole_audit_log_is_detected` |
| Error handling | Generic 500 message; internals not returned | Code review |
| HTTP headers | API: nosniff, no-referrer, DENY framing, no-store. Web: Content-Security-Policy, nosniff, no-referrer | `test_security_headers` |
| Secrets | Keys only from environment; `.env` git-ignored; nothing sent to the browser except the API URL | Review of repository |
| Trace masking | On unless `MASK_TRACE_VALUES=false`: supplier names, document names, model inputs and outputs and analysis triggers are replaced by short hashes. What-if runs write no spans | `test_the_analysis_trigger_is_masked_in_traces`, `test_hypothetical_runs_write_no_spans` |
| Dependency scanning | npm audit and pip-audit in CI. CVE-2026-137940 (Pillow ImageMath) is ignored there: the project does not use ImageMath and no confirmed fix was available on 1 January 2027 | `.github/workflows/ci.yml` |
| No outbound messages | Supplier communication is a sandbox inbox | By design |

## Recommendations before real use

- Keep the audit key in a key service and anchor the chain head outside the database, so that a restored or rewritten database is detectable.
- Move sessions to Secure, HttpOnly cookies with CSRF protection.

- Replace demonstration sign-in with the organisation's identity provider (OIDC or SAML) and add multi-factor authentication for approvers.
- Rate limiting and request size limits at the gateway.
- Separation of duties enforced by the identity provider: today a buyer can create the approver account.
- Malware scanning of uploads before parsing, and parsing in a separate sandboxed process.
- Encryption at rest for the database and upload store, and managed key storage.
- Postgres row-level security as a second layer of workspace isolation.
- Off-site, append-only copy of the audit hash chain.
- Container scanning in CI, and an independent penetration test.
- A data processing agreement before sending any supplier text to a hosted model.

## Reporting a vulnerability

Open a private security advisory on the repository rather than a public issue.

## Known limitations before a pilot

- Exchange rates are fixed demonstration rates, not market rates.
- A buyer creates the approver's account and sets its first password, so separation of duties is not enforced.
- Setting `DEMO_SIGN_IN=false` also switches off local accounts.
- Sign-in attempts are limited in one process only, and the limit is checked after the password is hashed.
- The contract terms agent writes its audit entry without the purchase lock. A clash would fail one request.
- Requirements are read by keyword rules, which can misread unusual wording. A person must check the draft before approving it.
