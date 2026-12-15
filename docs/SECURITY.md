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
| Independent challenger | Re-reads every passage a counted figure rests on with its own word lists and reports unused prices; a blocking finding moves the decision to Human review required, so approval is refused | `test_challenger_blocks_verification_on_its_own_findings` |
| Revisions | Only a document that says it is a revision, or a reply to a question, supersedes earlier figures; otherwise a disagreement is a contradiction | `test_conflicting_later_brochure_does_not_silently_win` |
| Clarification replies are scoped | A reply may only answer the cost that was asked about | `test_reply_cannot_change_other_prices` |
| Sessions (not authentication) | **Demonstration sign-in only:** anyone can choose a synthetic person in the demo workspace. It is limited to that workspace and can be switched off (`DEMO_SIGN_IN=false`). Sessions are random 256-bit bearer tokens stored as SHA-256 hashes with a 12-hour expiry. Real authentication (an identity provider) is a recommendation, not implemented | `test_requires_sign_in`, `test_expired_session_rejected`, `test_workspace_isolation` |
| Role checks | Buyer, approver, auditor, supplier; checked on every route | `test_auditor_is_read_only`, award and inbox tests |
| Workspace isolation | Event, document, trace and report lookups are scoped to the user's workspace; absent and forbidden both return 404. Traces without an event are never listed (fixed after the independent review) | `test_workspace_isolation`, `test_supplier_cannot_read_event` |
| Supplier data minimisation | Supplier inbox returns the question only, never thresholds or rivals | `test_full_demo_flow` |
| Award integrity | Approver only; must name the current decision version (409 if stale); claimed atomically so concurrent approvals cannot both succeed; override and rejection need a reason; new evidence marks an earlier approval stale | `test_concurrent_awards_only_one_succeeds`, `test_award_goes_stale_when_evidence_changes` |
| Model output checks | If a model is configured, its rewording of a question is rejected when it adds or drops figures or contains instruction-like text | `test_unsupported_model_output_rejected` |
| Encryption at rest (documents) | Uploaded files sealed with Google Tink AEAD (AES-256-GCM), associated data binding workspace, event and content hash. In development a local keyset is created with owner-only permissions; production must supply a KMS-protected keyset | `test_documents_encrypted_at_rest` |
| Deletion | A buyer can delete an event's documents (files and rows), analyses and approvals; the audit chain keeps a deletion record | `test_delete_event_removes_files_and_keeps_audit` |
| Upload validation | Extension allow-list, magic-byte check, 10 MB limit, filename sanitised, stored under a hash prefix | `test_upload_validation`, ingestion tests |
| Input validation | Pydantic models with length limits; what-if values finite, zero or more, at most 10¹² | `test_whatif_validation_and_no_persistence` |
| Tamper-evident audit | Hash-chained entries per event; verification endpoint; entries are never deleted (including on demo reset); event ids are never reused. The chain head is not anchored outside the database, so deleting a whole chain directly in the database would not be detected (recommendation below) | `test_audit_tamper_detected` |
| Error handling | Generic 500 message; internals not returned | Code review |
| HTTP headers | API: nosniff, no-referrer, DENY framing, no-store. Web: Content-Security-Policy, nosniff, no-referrer | `test_security_headers` |
| Secrets | Keys only from environment; `.env` git-ignored; nothing sent to the browser except the API URL | Review of repository |
| Trace masking | `MASK_TRACE_VALUES=true` hashes supplier names and document names in span attributes | Code review only |
| Dependency scanning | npm audit and pip-audit run in the build; results in docs/QUALITY_CHECKS.md | Manual run, not yet in CI |
| No outbound messages | Supplier communication is a sandbox inbox | By design |

## Recommendations before real use

- Anchor the audit chain head outside the database (for example, a signed daily digest) so a deleted chain is detectable.
- Move sessions to Secure, HttpOnly cookies with CSRF protection.

- Replace demonstration sign-in with the organisation's identity provider (OIDC or SAML) and add multi-factor authentication for approvers.
- Rate limiting and request size limits at the gateway.
- Malware scanning of uploads before parsing, and parsing in a separate sandboxed process.
- Encryption at rest for the database and upload store, and managed key storage.
- Postgres row-level security as a second layer of workspace isolation.
- Off-site, append-only copy of the audit hash chain.
- Dependency and container scanning in CI, and an independent penetration test.
- A data processing agreement before sending any supplier text to a hosted model.

## Reporting a vulnerability

Open a private security advisory on the repository rather than a public issue.
