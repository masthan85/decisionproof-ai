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
.\update.ps1
```

```powershell
Copy-Item .env.example .env
```

The script creates the Python environment, installs the Python and web packages, and updates pip and npm. Copy `.env.example` only once: running that command again replaces your `.env`, including your keys.

If Windows blocks the script, run it this way instead. This allows it for that one run only.

```powershell
powershell -ExecutionPolicy Bypass -File .\update.ps1
```

The evaluation package is left out. If you have Rust and want it, also run:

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

On Windows, stop the API and the web app (Ctrl+C), then run:

```powershell
git checkout main
```

```powershell
.\update.ps1
```

The script pulls the code before installing. If a pip or npm update fails, it warns you and carries on. If the pull changes the script itself, the new steps apply from the next run.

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

1. Open http://localhost:3000, choose the demo and continue as Priya Shah, the buyer.
2. Choose "Start the demonstration". Four supplier quotes are read and compared.
3. Open a figure to see the passage it came from. Supplier D's migration cost is unknown, so no winner is named.
4. Approve the drafted question, then use the simulated supplier reply. A range is not accepted as a price; a firm figure changes the decision.
5. Switch to Daniel Okafor, the approver, to approve the award.

The app needs no keys. The next section adds the review agent and tracing.

## Run it with the review agent and Future AGI traces

The Claude key also switches on the "Read contract terms" button on the Supplier documents screen, which works without `DP_AGENT`. To score it on the labelled clauses, which costs money:

```powershell
.venv\Scripts\python evaluations/contract_terms.py
```

Both are optional. The agent has been tested only with scripted stand-ins and has not been run with a real model. It sends supplier passages to Anthropic and costs money, so use synthetic documents only. Read [docs/PRIVACY.md](docs/PRIVACY.md) first.

### 1. Get the keys

- Anthropic: create an API key at [platform.claude.com](https://platform.claude.com). API use needs its own credit; a Claude subscription does not cover it.
- Future AGI: create an account at [app.futureagi.com](https://app.futureagi.com), then go to Build, Keys, Create API key. The secret is shown once.

### 2. Edit `.env`

The file already has these lines, so change them rather than adding new ones.

```
LLM_PROVIDER=anthropic
DP_AGENT=1
ANTHROPIC_API_KEY=your-anthropic-key
FI_API_KEY=your-future-agi-key
FI_SECRET_KEY=your-future-agi-secret
MASK_TRACE_VALUES=false
```

Keep keys only in `.env`, and never paste a key into a chat, issue or screenshot. `MASK_TRACE_VALUES=true` replaces supplier values with short hashes before export; `false` keeps them readable for a synthetic demonstration.

### 3. Run and check

1. Stop the API and start it again. It reads `.env` only when it starts.
2. Open Settings in the app. Future AGI tracing should show as connected.
3. Start the demonstration afresh. The review can take up to a minute.
4. In Future AGI, open the `decisionproof-ai` project under Tracing and pick the newest `agent.analyse` trace. It should contain `agent.investigate`, with `llm.agent_turn` steps inside.

A result that needs a person's review can be normal, because the agent is allowed to hold a decision. More in [docs/FUTURE_AGI_INTEGRATION.md](docs/FUTURE_AGI_INTEGRATION.md).

## If something goes wrong

| What you see | What to do |
| --- | --- |
| `The term 'run:' is not recognized` | Copy only the command, without the words before it. |
| Python reports a missing module | Run `.\update.ps1`, then start the API again. |
| Settings does not show tracing as connected | Check both Future AGI keys in `.env` and restart the API. |
| The second review did not finish | Check the Anthropic key and credit, then the error in the `llm.agent_turn` step or the API window. |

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

## Use your own account

Choose "Create profile" on the front page. To have someone else approve awards or answer questions, open Settings and add them under "People in your workspace". Record whether each supplier meets your requirements on the Supplier documents screen.

## Run with Docker

Written but never run.

```bash
cp .env.example .env    # set POSTGRES_PASSWORD
docker compose up --build
```

This starts PostgreSQL, the API and the web app on localhost only.

## Use PostgreSQL without Docker

Set `DATABASE_URL=postgresql+psycopg://user:password@host:5432/decisionproof` in `.env`, then create the tables with `alembic upgrade head` from `apps/api` with that variable set. This was tested on PostgreSQL 16 in the original build.

## Before a pilot with real people

Switch the demonstration sign-in off, keep local accounts, and stop buyers creating their own approvers, in `.env`:

```text
DEMO_SIGN_IN=false
LOCAL_ACCOUNTS=true
DP_SEPARATE_ADMIN=true
FX_RATES_FILE=C:\path\to\rates.json
```

The buyer registers in the app. Whoever runs the server then adds the approver:

```powershell
cd apps/api
..\..\.venv\Scripts\python -m app.admin buyer_username approver_username "Approver Name" approver
```

On macOS or Linux, use `../../.venv/bin/python`.

The rates file holds the rates someone has approved, for all of GBP, USD, EUR and INR. The API does not start if the file is incomplete. Each decision version stores the ones it used:

```json
{"version": "2027-01 month end", "approved_by": "Finance", "as_of": "2027-01-02",
 "rates_to_gbp": {"GBP": "1", "USD": "0.80", "EUR": "0.86", "INR": "0.0095"}}
```

## Settings and hosting

Every setting is listed with a comment in [.env.example](.env.example). Never commit `.env`. Hosting notes are in [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).
