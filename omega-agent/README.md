# Omega agent

An [Omega](https://github.com/future-agi/omega) agent that takes a folder of supplier quotations to a decision ready for a person to approve. It works through the DecisionProof API as a buyer.

## Run it

Start DecisionProof AI first (see [SETUP.md](../SETUP.md)). You need Node 22.18 or later and a Claude API key.

```bash
cd omega-agent
npm ci
```

Put `ANTHROPIC_API_KEY=` and your key in the project's `.env` file, which the agent reads. A variable already set in your shell takes precedence.

```bash
npm run agent -- --folder jobs/office-software "Compare these quotations and get them ready for approval"
```

A job folder holds one folder per supplier, with their quotation files (a file is accepted only for the supplier whose folder holds it), and any notes at the top. The command prints a job id. If the job is stopped, carry on with:

```bash
npm run agent -- --resume <job id>
```

Settings: `DP_API_URL` (default `http://127.0.0.1:8000`), `DP_USERNAME` and `DP_PASSWORD` for a local account (otherwise the demonstration buyer), `DP_AGENT_MODEL` (default `anthropic:claude-haiku-5-5`).

## Using Gemini instead of Claude

Add a [Google AI Studio](https://aistudio.google.com/apikey) key and the model to `.env`:

```text
GEMINI_API_KEY=your-key
DP_AGENT_MODEL=gemini:gemini-3.8-flash
```

Replace `your-key` completely. This changes the agent only; the application's own model features still follow `LLM_PROVIDER`.

## More than one model

`DP_AGENT_MODEL` can list several, best first, separated by commas:

```text
DP_AGENT_MODEL=gemini:gemini-3.8-flash,groq:openai/gpt-oss-120b
```

If one runs out of allowance, is busy or rejects the request, the next carries on the same job. The output says when it switches and which model wrote the summary. Each online provider needs its own key in `.env` (`ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, `GROQ_API_KEY`, `OPENROUTER_API_KEY`, `OPENAI_API_KEY`). Switching gives no extra allowance, so try each listed model on its own before relying on it.

## When something goes wrong

The agent checks that the application is running before it spends a model call. If the model is busy or rate limited, it waits and tries again, then stops with the reason and the command to resume.

## What is reported

The agent's summary is the model's own words. The status below it comes from the application and separates what blocks approval from optional steps that were not done.

## Traces

With `FI_API_KEY` and `FI_SECRET_KEY` also in `.env`, Omega sends each run's trace to Future AGI: the agent run, each model call and each tool call, under `FI_PROJECT_NAME`. Message content is left out unless you set `OMEGA_FI_CAPTURE_CONTENT=true`. The agent waits for the trace to be sent and says whether Future AGI accepted it. Turn this off with `OMEGA_FI_TRACING=off`.

## What it may do

It can open a purchase, add quotations, run the analysis, read contract terms, read the drafted questions and list what is outstanding. It has no tool to approve criteria, confirm requirements, send a question or award, and no web access. The status printed at the end comes from the application, not from the model.

## Carrying on after a stop

Each job has its own purchase, with the job id in its title, and can only work on that one. The application holds one purchase for each job id, so a job cannot create a second one, even from two processes at once. Two jobs with the same title do not share evidence.

Omega journals each tool call. A resumed job replays finished calls instead of making them again, and every tool is also safe to run twice. A replayed reading can be older than the application's current state, which is why the final status is fetched again.

## Tested and not tested

`npm test` (set `PYTHON` to an interpreter with the API's packages) kills a job with `SIGKILL` part way, resumes it and checks that nothing was done twice. The tests use a stand-in that follows a fixed plan. It has completed one run on the sample job with Gemini. It has not run with Claude, and how well either plans an unfamiliar task is not measured.
