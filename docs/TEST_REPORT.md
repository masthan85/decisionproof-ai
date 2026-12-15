# Test report

Executed in the build environment on 15 December 2026 (Python 3.13, Node 22, Chrome stable). Counts are from the final runs; earlier failing runs and their fixes are logged in `DEVELOPMENT_PROGRESS.md`.

## Backend (pytest)

`python -m pytest -q tests/python` (from the repository root)

| Database | Result |
| --- | --- |
| SQLite (default) | 58 passed, 0 failed |
| PostgreSQL 16 (local server, schema created by the Alembic migration) | 58 passed, 0 failed |

Coverage by area:

- **Money and ingestion (13):** GBP, USD, EUR and INR parsing including Indian digit grouping and k suffix; Decimal conversion; rejection of disguised executables, unknown extensions and corrupt PDFs; locators for PDF, spreadsheet and Word; hidden PDF text marked.
- **Engine (28):** demo totals derived from documents; unknown never zero; misleading headline; £5,000 threshold; every priced figure cited and passing the gate; hidden instruction detected and ignored; unsupported certification flagged; independent recalculation agrees; what-if boundaries £4,999.99, £5,000, £5,000.01, £7,500, £3,000; what-if never verified; supplier replies of £7,500 and £3,000; bare-figure reply; reply cannot change other prices; revised quote supersedes; contradictions block verification; duplicates counted once; currency conversion; monthly and annual bases; estimates flagged; failing mandatory requirement; unreadable document; visible injected instruction; weighted mode; criteria changed after approval.
- **API (17):** sign-in required; 12-hour session expiry; full demo flow including supplier inbox isolation, wrong supplier blocked, stale award refused, double award refused; approval needs a justified recommendation and overrides need a 15-character reason; what-if validation (negative, text, NaN, Infinity, 1e20) and no persistence; workspace isolation; supplier cannot read events; auditor read-only; upload type, size, unknown supplier and path traversal; duplicate upload ignored; criteria re-approval versioning; audit tamper detected; traces recorded and not claimed as exported; RFQ Markdown and Word export; PDF page rendering; security headers; honest integration status.

## Browser (Playwright)

`cd apps/web && CHROME_PATH=/usr/bin/google-chrome npx playwright test` (specs in `tests/e2e`)

| Project | Viewport | Result |
| --- | --- | --- |
| chromium-desktop | 1440 × 900 | 2 passed |
| chromium-tablet | 768 × 1024, touch | 2 passed |
| chromium-mobile | Pixel 7 emulation | 2 passed |

Total: 6 passed, 0 failed.

The journey test drives the whole demo through the interface: start the demonstration, check the live state and headline finding, type the five what-if boundary values, reject a negative value, open evidence for a cited and an unknown figure, find the hidden instruction, approve the clarification, reply as Supplier D, award as the approver, and verify the audit chain as the auditor. The layout test checks every event screen plus Reliability and Settings for horizontal overflow, and checks keyboard focus is visible. Screenshots are in `docs/screenshots`.

## Not tested

- **Firefox and WebKit.** Their browser builds could not be downloaded in the build environment. The configuration includes them (`PW_ALL_BROWSERS=1` after `npx playwright install`), but they have not been run.
- **Docker Compose.** No Docker daemon was available. The images and Compose file are untested; the same API and migration were run against PostgreSQL directly.
- **Future AGI export and the language-model adapter.** No keys. Code paths exist; behaviour with real services is unverified.
- **OCR of scanned documents.** The code path exists (Tesseract); no scanned fixture is in the suite.
- **Load, concurrency beyond the stale-version check, and penetration testing.**
- **Screen reader testing.** Semantic structure, labels, focus and reduced motion were built in; no assistive-technology session was run.

## Defects found by testing

Eleven defects were found and fixed during the build (D-001 to D-011 in `DEVELOPMENT_PROGRESS.md`). The most important: a supplier reply was read as a licence change (D-002), held-out wording for "included" was missed (D-009), thresholds were compared with an incomplete rival (D-010), and a what-if value could produce "Verified" (D-011, found by reviewing the interface).
