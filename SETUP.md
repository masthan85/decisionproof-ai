# Install and use DecisionProof AI

This is the one place for install and usage steps. Run every command from the repository root unless a step says otherwise.

## What you need

- Python 3.12 or later
- Node 22 or later
- Git
- Optional: Tesseract, to read scanned documents
- Optional: a Rust toolchain (from [rust-lang.org](https://www.rust-lang.org/tools/install)), only for the evaluation package on Windows

## Install on Windows

```powershell
python -m venv .venv
```

```powershell
.venv\Scripts\python -m pip install -e packages/evidence-engine -e packages/financial-engine -e packages/decision-engine -e agents/requirements -e agents/extraction -e agents/verification -e agents/challenger -e agents/clarification -r apps/api/requirements.txt -r apps/api/requirements-dev.txt
```

```powershell
npm ci
```

```powershell
Copy-Item .env.example .env
```

This installs everything needed to run the app and its tests. It leaves out the evaluation package. If you have Rust and want it, also run:

```powershell
.venv\Scripts\python -m pip install -r evaluations/requirements.txt
```

## Install on macOS or Linux

```bash
make setup
cp .env.example .env
```

`make setup` includes the evaluation package.

## After pulling new code

On Windows, stop the API and the web app, then run one script. It pulls the code, updates pip and npm to their latest releases, and installs the project packages at the listed versions.

```powershell
.\update.ps1
```

If Windows blocks the script, run it this way instead. This allows it for that one run only.

```powershell
powershell -ExecutionPolicy Bypass -File .\update.ps1
```

On macOS or Linux, run `git pull` and then `make setup`.

## Start the app

Use two terminals.

Terminal 1, the API on http://localhost:8000:

```powershell
.venv\Scripts\python -m uvicorn app.api:app --app-dir apps/api --env-file .env
```

On macOS or Linux, use `.venv/bin/python` in place of `.venv\Scripts\python`.

Terminal 2, the web app on http://localhost:3000:

```powershell
npm run dev
```

For a production build instead, run `npm run build` and then `npm start -w apps/web`.

The app stores data in SQLite by default. No keys are needed. All organisations, people and documents in the demonstration are synthetic.

## Use it

1. Open http://localhost:3000 and continue as Priya Shah, the buyer.
2. Choose "Start the demonstration". Four supplier quotes are read and compared.
3. Open a figure to see the passage it came from. Supplier D's migration cost is unknown, so no winner is named.
4. Approve the drafted question, then use the simulated supplier reply. A range is not accepted as a price; a firm figure changes the decision.
5. Switch to Daniel Okafor, the approver, to approve the award.

The 2 to 3 minute presentation script is in [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md).

## Optional: the review agent and Claude

The agent has been tested only with scripted stand-ins. It has never been run with a real model.

Set these in `.env`, then restart the API. It sends supplier passages to Anthropic and costs money, so use synthetic documents only. Read [docs/PRIVACY.md](docs/PRIVACY.md) first.

```
ANTHROPIC_API_KEY=
LLM_PROVIDER=anthropic
DP_AGENT=1
```

## Optional: Future AGI traces

On 23 December 2026 one rule-only demonstration run exported 44 spans and Future AGI's collector accepted them.

1. Create an account at [app.futureagi.com](https://app.futureagi.com), then go to Build, Keys, Create API key. The secret is shown once.
2. Put `FI_API_KEY` and `FI_SECRET_KEY` in `.env` and restart the API. Settings should show tracing as connected.
3. Run the demonstration, then look for the `decisionproof-ai` project in Future AGI.

Set `MASK_TRACE_VALUES=true` to replace supplier values with short hashes before export. More in [docs/FUTURE_AGI_INTEGRATION.md](docs/FUTURE_AGI_INTEGRATION.md).

## Check it

Backend tests:

```powershell
.venv\Scripts\python -m pytest -q tests/python
```

Browser tests, with the API and web app running:

```powershell
npx playwright install chromium
```

```powershell
npm run test:e2e
```

Scenario evaluation (needs the evaluation package):

```powershell
.venv\Scripts\python evaluations/scenarios.py
```

```powershell
.venv\Scripts\python evaluations/run.py --tag manual
```

Comparison of a first-price rule, a single prompt, the rules, and the rules with the agent. This free form needs no key and runs on three older cases:

```powershell
.venv\Scripts\python evaluations/compare.py --cases evaluations/datasets/scenarios.jsonl --skip-estimates --limit 3 --arms first_price rules --tag smoke
```

Leave out `--arms` to include the model arms, which need the Claude settings above. Without `--cases` it runs the 60 frozen cases; check their labels ([evaluations/frozen/REVIEW.md](evaluations/frozen/REVIEW.md)) before the first such run, and do not use them to tune the agent.

## Run with Docker

Written but never run.

```bash
cp .env.example .env    # set POSTGRES_PASSWORD
docker compose up --build
```

This starts PostgreSQL, the API and the web app on localhost only.

## Use PostgreSQL without Docker

Set `DATABASE_URL=postgresql+psycopg://user:password@host:5432/decisionproof` in `.env`, then create the tables with `alembic upgrade head` from `apps/api` with that variable set. This was tested on PostgreSQL 16 in the original build.

## Settings and hosting

Every setting is listed with a comment in [.env.example](.env.example). Never commit `.env`. Hosting notes are in [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).
