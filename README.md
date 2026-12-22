# DecisionProof AI

**Every recommendation must survive a challenge.**

Supplier quotes are written to look cheap. DecisionProof reads them, cites every figure it uses, keeps unknown costs unknown, challenges its own result, and tells the buyer what would have to be true for its recommendation to be wrong. It will not recommend a supplier until the evidence supports one.

Built for Future AGI Hacks (Track 01). All organisations, people and documents in this repository are synthetic.

## What it does, in one example

Four suppliers bid for a three-year data platform. Supplier B has the lowest licence price. DecisionProof reads B's spreadsheet and email and finds implementation, support, migration and estimated hosting on top: B looks £18,000 cheaper than A but costs £26,000 more. Supplier D's migration price is "to be confirmed", so D totals £145,000 plus an unknown. DecisionProof refuses to call a winner and works out why: D beats A only if migration is under £5,000. It drafts one question to D, the buyer approves it, D replies £7,500 in the sandbox inbox, and the decision becomes "Verified recommendation: Supplier A, £2,500 below Supplier D". The approver awards it, and every step sits in a hash-chained audit log.

None of these results are hardcoded. They are computed from the five files in `demo/suppliers`, and a judge can type any value for D's migration and watch the decision move.

## The review agent (built, never run with a real model)

With `DP_AGENT=1` and a Claude API key, a tool-using agent reads the passages after the rules have run. It can note a possible price, draft a question or hold a result for a person. It cannot change a figure or name a winner. It is off by default, and it has only been tested against scripted stand-ins: **no live model call has been made**, so nothing here shows how well it works. `evaluations/compare.py` is ready to compare a single prompt, the rules and rules with the agent on 60 frozen cases; that comparison has not been run.

## Repository layout

```
apps/web          Next.js interface          apps/api        FastAPI workflow, gates, audit, tracing
agents/           requirements, extraction, verification, challenger, clarification
packages/         evidence-engine, financial-engine, decision-engine, ui
evaluations/      labelled scenarios, runner, Future AGI evaluator, results
demo/             synthetic supplier documents and presenter scripts
infrastructure/   Dockerfiles            tests/          pytest and Playwright        docs/
```

## Run it

Requirements: Python 3.12+, Node 22, and optionally Tesseract for scanned documents.

```bash
make setup            # virtual environment with every package, and the npm workspace
make api              # FastAPI on http://localhost:8000 (SQLite by default)
make web              # Next.js on http://localhost:3000
```

Open http://localhost:3000, continue as Priya Shah and choose "Start the demonstration".

On Windows without `make`, run from the repository root:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-local.txt
npm ci
.venv\Scripts\python -m uvicorn app.api:app --app-dir apps/api --env-file .env
```

`--env-file` needs a `.env` copied from `.env.example`. `requirements-local.txt` includes the evaluation packages, which need a Rust toolchain on Windows; without one, leave out its `evaluations/requirements.txt` line and install `pytest` separately.

With Docker: `cp .env.example .env && docker compose up --build` starts PostgreSQL, the API and the web app on localhost. The Compose file is written but was not run in the build environment (no Docker daemon there); the API and its migrations were run against PostgreSQL 16 directly.

## Check it

```bash
make test             # backend: 183 tests
make e2e              # Playwright: full demo journey and layout checks at desktop, tablet and mobile widths
make eval             # 260 labelled scenarios in five splits, writes evaluations/results/latest.json
```

Results from the build environment are in [docs/TEST_REPORT.md](docs/TEST_REPORT.md) and [docs/EVALUATION_RESULTS.md](docs/EVALUATION_RESULTS.md).

## Future AGI

Set `FI_API_KEY` and `FI_SECRET_KEY` and every run is traced with Future AGI traceAI (agent, tool, guardrail and LLM spans). Without keys, spans are still recorded locally and shown on the Agent trace screen. Evaluation uses Future AGI `ai-evaluation` (local engine). Export to the Future AGI cloud has **not** been verified, because no keys were available during the build. See [docs/FUTURE_AGI_INTEGRATION.md](docs/FUTURE_AGI_INTEGRATION.md).

## Documents

| Topic | File |
| --- | --- |
| Product requirements | [docs/PRODUCT_REQUIREMENTS.md](docs/PRODUCT_REQUIREMENTS.md) |
| Architecture | [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) |
| Decision engine | [docs/DECISION_ENGINE.md](docs/DECISION_ENGINE.md) |
| Agent workflows | [docs/AGENT_WORKFLOWS.md](docs/AGENT_WORKFLOWS.md) |
| Data model | [docs/DATA_MODEL.md](docs/DATA_MODEL.md) |
| API | [docs/API_DOCUMENTATION.md](docs/API_DOCUMENTATION.md) (live OpenAPI at `/api/docs`) |
| Design system | [docs/DESIGN_SYSTEM.md](docs/DESIGN_SYSTEM.md) |
| Security and privacy | [docs/SECURITY.md](docs/SECURITY.md), [docs/PRIVACY.md](docs/PRIVACY.md) |
| Evaluation | [docs/EVALUATION_METHODOLOGY.md](docs/EVALUATION_METHODOLOGY.md), [docs/EVALUATION_RESULTS.md](docs/EVALUATION_RESULTS.md) |
| Competitors and innovation | [docs/COMPETITOR_ANALYSIS.md](docs/COMPETITOR_ANALYSIS.md), [docs/INNOVATION.md](docs/INNOVATION.md) |
| Demo and judging | [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md), [docs/JUDGES_QA.md](docs/JUDGES_QA.md), [docs/HACKATHON_SUBMISSION.md](docs/HACKATHON_SUBMISSION.md) |
| Deployment and release | [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md), [docs/RELEASE_CHECKLIST.md](docs/RELEASE_CHECKLIST.md) |
| Build log, decisions and defects | [DEVELOPMENT_PROGRESS.md](DEVELOPMENT_PROGRESS.md) |
| Quality, security and privacy checks | [docs/QUALITY_CHECKS.md](docs/QUALITY_CHECKS.md) |

## Licence

MIT is a placeholder, see [LICENSE](LICENSE). **Decision needed before public release:** the PDF library PyMuPDF is licensed under AGPL-3.0 (or a commercial licence). Either license this repository under AGPL-3.0, or replace PyMuPDF with permissively licensed libraries. See [docs/QUALITY_CHECKS.md](docs/QUALITY_CHECKS.md).
