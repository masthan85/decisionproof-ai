# Hackathon submission pack

**Title:** DecisionProof AI

**Tagline:** The procurement agent that won't pick a supplier until the evidence does.

**Track:** 01, agents that don't hallucinate.

**Stack:** Next.js 15, TypeScript, Tailwind 4; FastAPI, Pydantic, SQLAlchemy, Alembic; PostgreSQL or SQLite; PyMuPDF, openpyxl, python-docx, Tesseract; OpenTelemetry with Future AGI traceAI; Future AGI ai-evaluation; pytest and Playwright.

## 50-word description

DecisionProof reads supplier quotes in any format, cites every figure it uses and checks the citation is real. It never treats an unknown cost as zero. When evidence is missing it refuses to choose, calculates the exact figure that would decide it, asks only that question, and records every human approval.

## 150-word abstract

Comparing supplier quotes is where procurement decisions quietly go wrong: costs sit in emails, prices are "to be confirmed", and headline figures mislead. General-purpose assistants make this worse by stating figures no document contains. DecisionProof is an agent workflow that turns mixed supplier documents into cited cost lines, verifies each citation at its page, cell or paragraph, and normalises every quote over the full contract term. Unknown costs stay unknown. Instead of guessing, the agent computes the break-even value at which each gap would change the winner, drafts a clarification only when the answer matters, and re-decides when the supplier replies. A deterministic engine does the arithmetic; an independent checker recalculates it another way. Every decision is versioned, every approval is bound to a version, and every step is traced for Future AGI. On 160 labelled synthetic scenarios it made no unsafe recommendations and never counted an unknown as zero.

## Problem statement

Buyers compare quotes that are not comparable, and the cheapest-looking supplier is often not the cheapest. Missing figures are silently treated as zero. AI assistants add a new failure: confident answers built on numbers that are not in the documents.

## How it avoids hallucination (one paragraph)

DecisionProof does not let a language model produce any number that drives the decision. Every cost comes from a passage in a supplier document and must pass a provenance gate that re-opens the source at the cited location and confirms the amount is there. Missing costs are represented as unknown, never zero, and the engine refuses to recommend while any unknown could change the winner, stating the exact value at which it would. An independent checker recalculates every total by a second method, flags misleading headline prices and contradictions, and records any instruction hidden in a document without obeying it. What-if values are never stored and never produce a "verified" result.

## Future AGI evidence

- Spans for every agent, tool and guardrail step with OpenTelemetry and Future AGI span kinds, viewable on the Agent trace screen (screenshots in `docs/screenshots`).
- Future AGI `ai-evaluation` faithfulness run on 137 explanation sentences (mean 0.585, with its limits documented).
- A fix found by evaluation: D-009 (and D-010), with before and after runs in `docs/EVALUATION_RESULTS.md`.
- **Still needed from the author:** run with `FI_API_KEY` and `FI_SECRET_KEY` and capture screenshots from the Future AGI platform. Until then, describe export as implemented but unverified.

## Commercial viability (hypothesis)

Target: mid-market finance and procurement teams that run sourcing events without an enterprise suite, and consultancies running them for clients. The product's value is avoided overspend and an audit-ready decision record. Pricing per sourcing event or per seat. Not validated with customers.

## Roadmap

Real-document pilot; identity provider sign-in; Future AGI cloud evaluation in CI; language-model baseline comparison; contract terms (renewal uplift, exit costs) from long agreements; procurement-suite connectors.

## Pre-existing versus new work

Before the build: idea research and a scored shortlist, and six clickable mock screens. From 15 December 2026: all application code, synthetic documents, tests, evaluation datasets and harness, and documentation in this repository. No code was taken from the author's private design system.

## Checklist for the form

Public GitHub repository with README and setup steps · 2 to 3 minute video (see `DEMO_SCRIPT.md`) · track and stack (above) · Future AGI screenshots (needs keys) · hallucination paragraph (above).
