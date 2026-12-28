# Hackathon submission pack

**Title:** DecisionProof AI

**Tagline:** Every recommendation must survive a challenge.

**Alternative line:** AI that proves why a decision deserves your trust.

**Track:** 01, Real business problems. The theme for every track is "AI agents hallucinate. Build ones that don't."

**Stack:** Next.js 15, TypeScript, Tailwind 4; FastAPI, Pydantic, SQLAlchemy, Alembic; PostgreSQL or SQLite; PyMuPDF, openpyxl, python-docx, Tesseract; OpenTelemetry with Future AGI traceAI; Future AGI ai-evaluation; pytest and Playwright.

## 50-word description

DecisionProof reads supplier quotes in PDF, Word, Excel, CSV and email, cites every figure it uses and checks the citation. It counts only firm prices, never treats an unknown as zero, and challenges its own result. When evidence is missing it refuses to choose and asks for the one figure that decides it.

## 150-word abstract

Comparing supplier quotes is where procurement decisions quietly go wrong: costs sit in emails, prices are "to be confirmed", and headline figures mislead. AI assistants can invent figures. DecisionProof is an agent workflow that turns mixed supplier documents into cited cost lines, verifies each citation at its page, cell or paragraph, and normalises every quote over the full contract term. Unknown costs stay unknown. Instead of guessing, the agent computes the break-even value at which each gap would change the winner, drafts a clarification only when the answer matters, and re-decides when the supplier replies. A deterministic engine does the arithmetic; an independent checker recalculates it another way. Approvals are bound to a decision version, and every step is traced for Future AGI. New synthetic wording can still catch it out: on 100 unseen clauses, 2 of 14 verified recommendations were wrong before fixes.

## Three lines for the video

- Opening: "Supplier C appears £5,000 cheaper than A on licence price. Counting every firm cost, it is £4,000 more."
- Centre: "One missing number could change this entire decision. DecisionProof identified exactly which number to ask for."
- Close: "DecisionProof tells you what would have to be true for your recommendation to be wrong."

## Problem statement

Buyers compare quotes that are not comparable, and the cheapest-looking supplier is often not the cheapest. Missing figures are silently treated as zero. AI assistants add a new failure: confident answers built on numbers that are not in the documents.

## How it avoids hallucination (one paragraph)

DecisionProof does not let a language model produce any number that drives the decision. A cost counts only when its clause states one firm price for one named cost; ranges, unit rates, conditions, minimums, negations and partial terms become clarification questions instead. Every counted figure must pass a provenance gate that finds the quote at its cited location and confirms the amount is in it, and an independent challenger re-reads each cited passage with its own rules and can block approval. Missing costs are represented as unknown, never zero, and the engine refuses to recommend while any unknown could change the winner, stating the exact value at which it would. An independent checker recalculates every total by a second method, flags misleading headline prices and contradictions, and records any instruction hidden in a document without obeying it. What-if values are never stored and never produce a "verified" result.

## Future AGI evidence

- Spans for every agent, tool and guardrail step with OpenTelemetry and Future AGI span kinds, viewable on the Agent trace screen (screenshots in `docs/screenshots`).
- Future AGI `ai-evaluation` faithfulness run on 137 explanation sentences (mean 0.585, with its limits documented).
- An independent review that found real defects, and the fixes (docs/reviews, DEVELOPMENT_PROGRESS.md D-014 to D-020).
- A rule-only demonstration run exported 44 spans on 23 December 2026 and the collector accepted them. The first attempt showed that registration had been refused all along; fixed in `apps/api/app/tracing.py`.
- The run appears in project `decisionproof-ai`.
- **Still needed from the author:** capture screenshots of it.

**Not yet met for the bonus:** a fix made because a Future AGI trace or eval showed a fault, and a trace of a full run that includes model spans.

## Fixes found by our own tests

D-009, D-010, D-021 and D-022 were found by this repository's scenario runner (`evaluations/run.py`), not by Future AGI. Before-and-after runs are kept in `evaluations/results` and summarised in `docs/EVALUATION_RESULTS.md`.

## Agent review (say exactly this much)

A tool-using Claude agent can be switched on to read the quotes after the rules have run. It may only flag, ask or hold. It has been tested with scripted stand-ins and **never run with a real model**, so do not show it as working or quote any result for it. Without it, the workflow described above is rule-based: present it that way, and expect it to score lower on agent design.

## Commercial viability (hypothesis)

Target: mid-market finance and procurement teams that run sourcing events without an enterprise suite, and consultancies running them for clients. The product's value is avoided overspend and an audit-ready decision record. Pricing per sourcing event or per seat. Not validated with customers.

## Roadmap

Real-document pilot; identity provider sign-in; Future AGI cloud evaluation in CI; language-model baseline comparison; contract terms (renewal uplift, exit costs) from long agreements; procurement-suite connectors.

## Pre-existing versus new work

Before the build: idea research and a scored shortlist, and six clickable mock screens. From 15 December 2026: all application code, synthetic documents, tests, evaluation datasets and harness, and documentation in this repository. No code was taken from the author's private design system.

## Checklist for the form

Public GitHub repository with README and setup steps · 2 to 3 minute video (see `DEMO_SCRIPT.md`) · track and stack (above) · Future AGI trace and evaluation screenshots (still to capture) · hallucination paragraph (above).
