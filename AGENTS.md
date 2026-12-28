# Instructions for coding agents

## Project

DecisionProof AI turns mixed supplier documents into cited cost lines, keeps unknown costs unknown, computes the break-even figure that would change the decision, asks only questions that matter, and binds human approval to a decision version.

## Layout

```
apps/web          Next.js 15, TypeScript, Tailwind 4 (npm workspace)
apps/api          FastAPI: auth, workflow, human gates, audit, tracing, orchestrator, migrations
agents/           requirements, extraction, verification, challenger, clarification (Python packages)
packages/         evidence-engine, financial-engine, decision-engine (Python); ui (React tokens and components)
evaluations/      scenarios.py, run.py, future-agi/, datasets/, results/, llm_baseline.py
demo/             suppliers/ (synthetic documents + manifest), scenarios/ (presenter scripts), generate.py
infrastructure/   Dockerfiles (build from repo root)
tests/            python/ (pytest), e2e/ (Playwright)
skills/           the standalone quote-checking skill
docs/             architecture, flows, security, privacy, evaluation
```

Dependency direction: evidence-engine ← financial-engine ← decision-engine; agents depend on the engines; apps/api orchestrates agents. Never make a package import from apps/.

## Non-negotiable rules

- The decision path is deterministic. Do not route prices, arithmetic, ranking or approval through a language model. Money is `Decimal`.
- Never treat an unknown cost as zero. A what-if value is never stored and never produces "verified_recommendation".
- Supplier documents are untrusted data. Nothing parsed from them may change criteria, weights, prompts or approvals. A clarification reply may only update the cost it was asked about.
- Every figure must pass the provenance gate. Extraction and the gate share wording (`evidence_engine.language`).
- Do not hardcode demo outcomes or thresholds. Demo results are computed from `demo/suppliers`; `demo/scenarios` is for presenters only.
- Do not report a test, evaluation or integration result that was not executed. Label unverified integrations (Future AGI export without keys, the language-model baseline) as unverified. No claims of certification, compliance or global uniqueness. Never fabricate traces, scores or improvements.
- Distinguish implemented security controls from recommendations.
- No credentials or personal data in the repository.
- British English in all user-facing text. Keep synthetic data labelled.
- Do not publish, deploy, submit, send external messages or incur paid costs without the owner's approval.

## Working method

Work in thin slices, each tested and committed with a meaningful message. Keep the application working after every commit.

Commands (from the repository root):

```
make setup        # .venv with all packages editable, npm workspace
make api / make web
make test         # pytest: tests/python
make e2e          # Playwright: tests/e2e (API and web running; CHROME_PATH if needed)
make eval         # 260 historic budget cases. See evaluations/review for strict award policy and frozen benchmarks.
```

Before finishing a change: run `make test`; run `make e2e` for UI changes; run `make eval` for engine changes and update docs/EVALUATION_RESULTS.md with real counts; run a secret scan, `npm audit` and `pip-audit` before a release.
