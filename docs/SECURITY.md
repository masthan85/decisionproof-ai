# Security

This document separates controls that are **implemented and tested** from **recommendations** for a production deployment. DecisionProof holds no certification and makes no claim of regulatory compliance.

## Threat model in brief

Supplier documents are written by parties who benefit from a favourable decision. The main risks are: a document steering the outcome (prompt injection, hidden text, misleading layout); a figure being invented or misread; a decision being approved by the wrong person or on stale data; one organisation seeing another's data; and tampering with the record afterwards.

## Implemented and tested

| Control | How | Test |
| --- | --- | --- |
| No model in the decision path | Extraction, arithmetic, ranking and states are deterministic code | Engine tests; LLM disabled in tests |
| Documents cannot change rules | Criteria are fingerprinted on approval; document text is only parsed for prices; embedded instructions are recorded and ignored | `test_injection_detected_and_ignored`, `test_misleading_instruction_in_visible_text`, `test_criteria_change_after_approval_is_flagged` |
| Hidden text | White or sub-2-point PDF text is marked and never used for prices | `test_hidden_text_is_marked` |
| Provenance gate | Every figure must be found at its cited location | Engine tests; 2,248 of 2,248 priced figures in evaluation |
| Clarification replies are scoped | A reply may only answer the cost that was asked about | `test_reply_cannot_change_other_prices` |
| Authentication | Random 256-bit bearer tokens, stored as SHA-256 hashes, 12-hour expiry | `test_requires_sign_in`, `test_expired_session_rejected` |
| Role checks | Buyer, approver, auditor, supplier; checked on every route | `test_auditor_is_read_only`, award and inbox tests |
| Workspace isolation | Every event lookup is scoped to the user's workspace; absent and forbidden both return 404 | `test_workspace_isolation`, `test_supplier_cannot_read_event` |
| Supplier data minimisation | Supplier inbox returns the question only, never thresholds or rivals | `test_full_demo_flow` |
| Award integrity | Approver only; must name the current decision version (409 if stale); single award; override and rejection need a reason | Award tests |
| Upload validation | Extension allow-list, magic-byte check, 10 MB limit, filename sanitised, stored under a hash prefix | `test_upload_validation`, ingestion tests |
| Input validation | Pydantic models with length limits; what-if values finite, zero or more, at most 10¹² | `test_whatif_validation_and_no_persistence` |
| Tamper-evident audit | Hash-chained entries; verification endpoint | `test_audit_tamper_detected` |
| Error handling | Generic 500 message; internals not returned | Code review |
| HTTP headers | API: nosniff, no-referrer, DENY framing, no-store. Web: Content-Security-Policy, nosniff, no-referrer | `test_security_headers` |
| Secrets | Keys only from environment; `.env` git-ignored; nothing sent to the browser except the API URL | Review of repository |
| Trace masking | `MASK_TRACE_VALUES=true` hashes values in span attributes | Code review only |
| No outbound messages | Supplier communication is a sandbox inbox | By design |

## Recommendations before real use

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
