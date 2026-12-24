# Quality, security and privacy checks

The author's private design system (version 5.0) was used as the engineering foundation through its process, not its code: nothing from it is copied into this repository or needed to install or run DecisionProof. Its own checks were run from its checkout against this repository. The design-system repository was left unchanged (same commit before and after).

## Task selection

The design system's task planner was asked to route "Build DecisionProof AI: a procurement decision web application with a Next.js frontend, FastAPI backend, AI agents for document extraction, evidence verification and supplier clarification, evaluation datasets, security and privacy controls". It selected the **implement** route with the incremental-implementation guide (thin slices, each tested and committed) and asked for its privacy guidance to be applied. The repository restructure on 15 December 2026 followed that: three slices, each committed only after the tests passed.

Capabilities applied across the build:

| Capability | How it was applied |
| --- | --- |
| Frontend design route and design guidance | The quiet-paper visual system, one signature element, sentence case, no decorative defaults (docs/DESIGN_SYSTEM.md) |
| Engineering pass | Non-happy paths tested (expired session, denied role, other workspace, stale approval, failed read); real command outcomes reported; unrun tests marked as not run |
| Accessibility checks | 1440, 768 and mobile widths, keyboard focus, reduced motion, light and dark (Playwright) |
| Security guide | Server-side permission per object, two-tenant tests, CSP, keys only on the server, secret scanning, dependency audit |
| Privacy framework | review.json completed for this product and checked with the toolkit's privacy-review script |
| Independent review | Context-isolated adversarial reviewer (docs/reviews/INDEPENDENT_REVIEW_2026-12-15.md) |

## Results, 15 December 2026

| Check | Command | Result |
| --- | --- | --- |
| Secret scan | Toolkit secretlint configuration over all 173 tracked text files | 0 findings |
| npm dependencies | `npm audit --audit-level=low` | Initially 1 critical and 2 high (Next.js 15.5.9 and its bundled postcss and sharp). Fixed by Next.js 15.5.31 and pinned overrides for postcss 8.5.35 and sharp 0.35.6. Now 0 vulnerabilities |
| Python API dependencies | `pip-audit -r apps/api/requirements.txt` | Initially 48 advisories in starlette (via FastAPI 0.115) and litellm (via ai-evaluation). FastAPI upgraded to 0.168.1 (Starlette 1.10.0); ai-evaluation moved out of the API into `evaluations/requirements.txt`. Now no known vulnerabilities |
| Evaluation-only dependencies | pip-audit | **Open:** ai-evaluation 1.1.0, its latest release, requires litellm below 1.83 with openai below 2, which have published advisories. It runs offline on synthetic data, is not in the API image, and should be updated when Future AGI releases a compatible version |
| Privacy review completeness | toolkit `privacy-review.mjs docs/privacy/review.json` | "Review fields populated". Completeness only: the blockers it records (notice, retention, rights route) must be resolved before any real data |
| Backend tests | `python -m pytest -q tests/python` | 58 passed, after both upgrades |
| Browser tests | Playwright, Chromium, three sizes | 6 passed, after the Next.js upgrade |
| Evaluation | `python evaluations/run.py` | 160/160, unchanged by the restructure |

## Second pass, after the owner's master instructions and the independent review (15 December 2026, evening)

| Check | Result |
| --- | --- |
| Secret scan (toolkit configuration) | 0 findings over 149 tracked text files |
| npm audit | 0 vulnerabilities |
| pip-audit, API requirements (now including Tink) | No known vulnerabilities |
| Clean installation | Fresh clone, new virtual environment, `pip install -r requirements-local.txt`, `npm ci`, `npm run build`: build succeeded, 101 tests passed. Nothing from the design system is needed |
| Backend tests | 101 passed on SQLite and on PostgreSQL 16 |
| Browser tests | 10 passed, 2 skipped (visual baseline for desktop only) |
| Evaluation | 260/260 after fixes; first runs of new splits 21/40 and 48/60 with 0 unsafe |

## Licence review

| Component | Licence | Assessment |
| --- | --- | --- |
| Most Python and npm dependencies | MIT, Apache-2.0, BSD, ISC, PSF, MPL-2.0 | Compatible with any repository licence |
| **PyMuPDF** (PDF reading and page rendering, plus its helper packages) | **AGPL-3.0 or Artifex commercial licence** | **Decision needed.** A network service built on AGPL code must offer its complete source to users. Options: license this repository AGPL-3.0 (no code change), buy a commercial licence, or replace PyMuPDF with pdfplumber (MIT) and pypdfium2 (Apache-2.0/BSD), which would need the PDF reader and hidden-text detection rewritten and retested |
| psycopg and psycopg-binary | LGPL-3.0 | Used as an unmodified library; acceptable |
| sharp's bundled libvips (optional Next.js image optimiser, unused) | LGPL-3.0 | Not used by the application |
| Levenshtein (pulled in by ai-evaluation) | GPL-2.0-or-later | Evaluation-only, not in the API image; acceptable for development use, review before redistributing an evaluation image |
| ai-evaluation | No licence in its package metadata | Check Future AGI's repository licence before redistribution |
| Geist and Geist Mono fonts | OFL-1.1 | Compatible |
| Synthetic documents, screenshots, logo | Created for this project | No third-party material |

## Security guide items not yet adopted

Recorded as risks with owners, per the guide: HttpOnly cookie sessions with CSRF protection instead of a bearer token in sessionStorage; identity provider and MFA for approvers (sign-in is a demonstration selector); a KMS-protected keyset for the document encryption that is now implemented with Tink, and encryption of database fields; CSP introduced in report-only mode first; an ASVS-based risk register; CI running these checks on every push. Owner: product owner, before any real-data pilot.
