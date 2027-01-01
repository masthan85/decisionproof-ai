# Data model

SQLAlchemy 2 models in `apps/api/app/db.py`; schema migration in `apps/api/migrations` (Alembic). SQLite by default, PostgreSQL 16 tested.

| Table | Key fields | Notes |
| --- | --- | --- |
| workspaces | id, name, is_demo | Tenancy boundary |
| users | id, workspace_id, name, title, role, supplier_name | Roles: buyer, approver, auditor, supplier |
| session_tokens | token_hash, user_id, created_at | Only the SHA-256 of a token is stored |
| events | workspace_id, title, requirement, spec, criteria, criteria_version, criteria_hash, criteria_approved_by, rfq, rfq_status, stage, award, is_demo | One sourcing decision |
| suppliers | event_id, name, organisation, eligibility | confirmed, ineligible, unclear or not_checked; older rows say eligible, which is treated as not checked |
| documents | event_id, supplier, name, version, sha256, path, status, error, pages, spans, warnings, source, context | `spans` holds each passage with its locator; `source` is upload or sandbox_reply; `context` records which question a reply answers |
| clarifications | event_id, supplier, key, detail, question, status, approved_by, response, response_document_id | draft → sent → answered, or rejected / withdrawn |
| decision_versions | event_id, version, trigger, state, recommended, snapshot, change_summary | A new version only when the result changes; `snapshot` is the full analysis |
| approvals | event_id, gate, outcome, reason, actor, role, ref | Criteria, RFQ, clarification and award gates |
| audit | event_id, seq, actor, action, detail, prev_hash, hash | Hash chain per event |
| audit_heads | chain, seq, mac | Keyed signature over the last entry of each chain |
| local_profiles | username, user_id, salt, verifier | Local accounts; scrypt hash |
| term_reviews | event_id, manifest, result, created_by, created_at | Latest contract term reading; removed with the event |
| trace_spans | trace_id, span_id, parent_id, event_id, name, kind, start, duration_ms, status, attributes, exported_to_future_agi | Local copy of every span |

The analysis snapshot contains: decision (state, recommendation, ranking, thresholds, headline findings, explanation, next action), per-supplier components with term amounts and line ids, every cost line with its evidence (document, version, locator, quote, read method, gate result), findings, questions, detected instructions and the exchange-rate version.
