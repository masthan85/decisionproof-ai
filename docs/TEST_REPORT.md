# Test report

**Current status.** See [remediation results and outstanding verification](reviews/REMEDIATION.md). The original build report below predates the firm-only award policy and optional model investigation. Earlier test counts do not certify this revision.

Executed in the build environment on 15 December 2026 (Python 3.13, Node 22, Chrome stable). Counts are from the final runs; failing runs and their fixes are logged in `DEVELOPMENT_PROGRESS.md`.

## Backend (pytest)

`python -m pytest -q tests/python` (from the repository root)

| Database | Result |
| --- | --- |
| SQLite (default) | 101 passed, 0 failed |
| PostgreSQL 16 (local server, schema from the Alembic migrations) | 101 passed, 0 failed |
| Fresh clone, new virtual environment, no access to the design system | 101 passed, 0 failed |

| File | Tests | Covers |
| --- | --- | --- |
| test_money_and_ingestion.py | 13 | GBP, USD, EUR, INR parsing including Indian grouping; Decimal conversion; rejection of disguised, unknown and corrupt files; locators for PDF, Excel and Word; hidden PDF text |
| test_engine.py | 28 | Demo totals derived from documents; unknown never zero; headline finding; £5,000 threshold; citations; injection; certification claims; second calculation path; what-if at £4,999.99, £5,000, £5,000.01, £7,500, £3,000; replies; revisions; contradictions; duplicates; currencies; bases; estimates; mandatory failure; unreadable files; weighted mode; criteria change |
| test_adversarial.py | 32 | The independent reviewer's own cases: negations, unit rates, minimums, partial terms, exclusions, conditional discounts, conflicting later documents, explicit revisions, policy-style injection, tax treatment, eleven unsettled replies, four firm replies, conflicting replies, out-of-scope replies, hidden Word and Excel text, challenger blocking |
| test_api.py | 28 | Sign-in, session expiry, roles, workspace isolation (including traces), supplier inbox isolation, award gate, stale version, double award, concurrent awards (4 threads, exactly one succeeds), stale approval after new evidence, repeated reply, what-if validation and no persistence, scenarios, sensitivity curve, encryption at rest, deletion, upload validation, duplicate upload, criteria versioning, audit tamper detection, trace recording, RFQ export, PDF page rendering, security headers, honest integration status, failed model call, rejected model wording, Future AGI unavailable, simulated reply limited to the demo |

## Browser (Playwright)

`cd apps/web && CHROME_PATH=/usr/bin/google-chrome npx playwright test` (specs in `tests/e2e`)

| Project | Viewport | Result |
| --- | --- | --- |
| chromium-desktop | 1440 × 900 | 4 passed |
| chromium-tablet | 768 × 1024, touch | 3 passed, 1 skipped |
| chromium-mobile | Pixel 7 emulation | 3 passed, 1 skipped |

Total: 10 passed, 0 failed, 2 skipped (the visual-regression baseline is kept for desktop only).

- **Journey:** live state and headline finding; five what-if boundaries; negative input rejected; evidence for a cited and an unknown figure; hidden instruction found; clarification approved; reply as Supplier D; award as the approver; audit chain checked as the auditor.
- **Guided demonstration:** crossover chart and agent activity visible; a range reply keeps the decision blocked and drafts a follow-up; a £3,000 reply reverses the decision to Supplier D; no console errors.
- **Layout:** every event screen plus Reliability and Settings has no horizontal overflow at all three sizes, and keyboard focus is visible.
- **Visual regression:** the sign-in page is compared with a stored baseline. The baseline was created in the build environment on 15 December 2026.

Screenshots are in `docs/screenshots`.

## Not tested

- **Firefox and WebKit.** Their browsers could not be downloaded in the build environment. The configuration runs them with `PW_ALL_BROWSERS=1` after `npx playwright install`.
- **Docker Compose.** No Docker daemon was available.
- **Future AGI export and the language-model adapter against real services.** No keys. Failure paths are tested with simulated failures.
- **OCR of scanned documents.** Code path exists; no scanned fixture.
- **Load testing, penetration testing and screen-reader sessions.**
