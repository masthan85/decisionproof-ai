# API

FastAPI. Interactive OpenAPI documentation is served at `http://localhost:8000/api/docs` and the schema at `/api/openapi.json`. All routes except sign-in and health need `Authorization: Bearer <token>`. Errors return `{"detail": "..."}` with 400 (invalid input), 401 (signed out or expired), 403 (role), 404 (absent or in another workspace), 409 (state conflict such as a stale decision version), 413 (upload too large) or 422 (validation).

| Method and path | Who | Purpose |
| --- | --- | --- |
| GET /api/auth/users | anyone | Demonstration people to sign in as |
| POST /api/auth/login `{user_id}` | anyone | Returns `{token, user}`; token valid 12 hours |
| GET /api/me | signed in | Current user |
| GET /api/events | buyer, approver, auditor | Events in the workspace with current state |
| POST /api/events `{title, requirement}` | buyer | Create an event; drafts a specification and criteria |
| GET /api/events/{id} | staff | Event, specification, criteria, documents and latest analysis |
| PUT /api/events/{id}/criteria `{criteria}` | buyer | Save a new criteria version (needs re-approval) |
| POST /api/events/{id}/criteria/approve | buyer, approver | Approve and fingerprint criteria; drafts the RFQ |
| POST /api/events/{id}/rfq/approve `{markdown?}` | buyer | Approve the RFQ (nothing is sent) |
| GET /api/events/{id}/rfq.md, rfq.docx | staff | Export the RFQ |
| POST /api/events/{id}/suppliers `{name, organisation}` | buyer | Add a supplier |
| POST /api/events/{id}/documents (multipart: supplier, file) | buyer | Upload and read a document |
| GET /api/documents/{id} | staff | Document passages with locators |
| GET /api/documents/{id}/page/{n} | staff | PDF page as PNG, for evidence highlighting |
| POST /api/events/{id}/analyse | buyer | Run the analysis; creates a decision version if anything changed |
| POST /api/events/{id}/whatif `{overrides: {"Supplier D::migration": "7500"}}` | staff | Hypothetical result; never stored |
| GET /api/events/{id}/versions | staff | Decision replay with change explanations |
| GET /api/events/{id}/clarifications | staff | Drafted, sent and answered questions |
| POST /api/clarifications/{cid} `{action: approve, edit, reject; text?}` | buyer | Human gate for each question |
| GET /api/supplier/inbox | supplier | Questions addressed to this supplier only |
| POST /api/supplier/clarifications/{cid}/reply `{text}` | addressed supplier | Reply; triggers re-analysis |
| POST /api/events/{id}/award `{action: approve, override, reject; version; supplier?; reason?}` | approver | Award gate; 409 if `version` is not the latest |
| GET /api/events/{id}/approvals | staff | Every human gate decision |
| GET /api/events/{id}/audit | staff | Hash-chained log with verification |
| GET /api/events/{id}/report, report.md | staff | Decision report |
| GET /api/traces?event_id= | staff | Locally stored spans |
| GET /api/reliability | signed in | Latest evaluation results |
| GET /api/settings/status | signed in | Integration status, rates, limits |
| POST /api/demo/reset | buyer | Recreate the synthetic demonstration event |
| POST /api/demo/{id}/load-responses | buyer | Load the five synthetic supplier documents and analyse |
| GET /api/health | anyone | Liveness |
