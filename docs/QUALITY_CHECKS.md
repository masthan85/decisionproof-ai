# Quality, security and privacy checks

The author's private design system (version 5.0) was used as the engineering foundation through its process, not its code: nothing from it is copied into this repository or needed to install or run DecisionProof. Its own checks were run from its checkout against this repository. The design-system repository was left unchanged (same commit before and after).

## Task selection

The design system's task planner was asked to route "Build DecisionProof AI: a procurement decision web application with a Next.js frontend, FastAPI backend, AI agents for document extraction, evidence verification and supplier clarification, evaluation datasets, security and privacy controls". It selected the **implement** route with the incremental-implementation guide (thin slices, each tested and committed) and asked for its privacy guidance to be applied. The repository restructure on 15 December 2026 followed that: three slices, each committed only after the tests passed.

Capabilities applied across the build:

| Capability | How it was applied |
| --- | --- |
| Frontend design route and design guidance | The assay-ledger visual system, one signature element, sentence case, no decorative defaults (docs/DESIGN_SYSTEM.md) |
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

## Security guide items not yet adopted

Recorded as risks with owners, per the guide: HttpOnly cookie sessions with CSRF protection instead of a bearer token in sessionStorage; identity provider and MFA for approvers; field-level authenticated encryption (Google Tink AEAD for the Python backend) and managed keys; CSP introduced in report-only mode first; an ASVS-based risk register; CI running these checks on every push. Owner: product owner, before any real-data pilot.
