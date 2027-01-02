# API

FastAPI. Interactive OpenAPI documentation is served at `http://localhost:8000/api/docs` and the schema at `/api/openapi.json`. All routes except sign-in and health need `Authorization: Bearer <token>`. Errors return `{"detail": "..."}` with 400 (invalid input), 401 (signed out or expired), 403 (role), 404 (absent or in another workspace), 409 (state conflict such as a stale decision version), 413 (upload too large) 422 (validation) or 429 (too many sign-in attempts).

| Method and path | Who | Purpose |
| --- | --- | --- |
| POST /api/events with `job_id` | buyer | One purchase for each job id; asking again returns it with `already_existed` |
| GET /api/auth/users | same computer only, or anyone when `DEMO_SIGN_IN=true` | Demonstration people to sign in as (not authentication) |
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
| PUT /api/events/{id}/suppliers/{name}/eligibility `{eligibility: confirmed, ineligible, unclear, not_checked; note}` | buyer | Record what was checked; re-analyses and marks an earlier award stale |
| GET, POST /api/team `{username, password, name, role, supplier?}` | buyer of a local workspace | List or add colleagues; not available in the demonstration |
| GET /api/events/{id}/assurance | staff | Pre-approval checks, stress test and negotiation points; writes nothing but trace spans |
| GET /api/events/{id}/terms | staff | Latest contract term reading, whether a model is configured and whether documents have changed since |
| POST /api/events/{id}/terms | buyer | Run the contract terms agent; 409 without a Claude key |
| GET /api/events/{id}/versions/{version}/replay | staff | Re-run a stored version and list any differences |
| POST /api/events/{id}/documents (multipart: supplier, file) | buyer | Upload and read a document |
| GET /api/documents/{id} | staff | Document passages with locators |
| GET /api/documents/{id}/page/{n} | staff | PDF page as PNG, for evidence highlighting |
| POST /api/events/{id}/analyse | buyer | Run the analysis; creates a decision version if anything changed |
| POST /api/events/{id}/whatif `{overrides: {"Supplier D::migration": "7500"}}` | staff | Hypothetical result; never stored |
| GET /api/events/{id}/sensitivity | staff | Ranking crossover for each gap that can change the winner (engine run per point; nothing saved) |
| POST /api/events/{id}/scenarios `{scenarios: [{name, overrides}]}` | staff | Compare up to six named what-if sets side by side (nothing saved) |
| DELETE /api/events/{id} | buyer | Delete an event's documents, analyses and approvals; the audit chain keeps a record |
| GET /api/events/{id}/versions | staff | Decision replay with change explanations |
| GET /api/events/{id}/clarifications | staff | Drafted, sent and answered questions |
| POST /api/clarifications/{cid} `{action: approve, edit, reject; text?}` | buyer | Human gate for each question |
| GET /api/supplier/inbox | supplier | Questions addressed to this supplier only |
| POST /api/supplier/clarifications/{cid}/reply `{text}` | addressed supplier | Reply; triggers re-analysis |
| POST /api/events/{id}/award `{action: approve, override, reject; version; supplier?; reason?}` | approver | Award gate; 409 if `version` is not the latest, or on approval while a required check has not passed |
| GET /api/events/{id}/approvals | staff | Every human gate decision |
| GET /api/events/{id}/audit | staff | Hash-chained log with verification |
| GET /api/events/{id}/report, report.md | staff | Decision report |
| GET /api/traces?event_id= | staff | Locally stored spans |
| GET /api/reliability | staff | Latest evaluation results |
| GET /api/settings/status | staff | Integration status, rates, limits, encryption, sign-in mode |
| POST /api/demo/reset | buyer | Recreate the synthetic demonstration event |
| POST /api/demo/{id}/load-responses | buyer | Load the five synthetic supplier documents and analyse |
| POST /api/demo/{id}/simulate-reply `{supplier, text}` | buyer, demo event only | Labelled simulated supplier reply through the same reply path |
| GET /api/health | anyone | Liveness |
