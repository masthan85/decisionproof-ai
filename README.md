# DecisionProof AI

**Every recommendation must survive a challenge.**

**The cheapest-looking quote is often not the cheapest.** In the demonstration, Supplier B's licence is £132,000, £18,000 below Supplier A's whole price of £150,000. Add the implementation, support and migration that B quotes separately and B is already at £161,000, £11,000 more than A, with hosting still only an estimate.

DecisionProof reads the quotes, cites every figure, and keeps an unknown cost unknown. What makes it different is that it works out the figure that would change the decision and asks only for that.

Built for Future AGI Hacks (problem statement: Real business problems; track: Best agent for a real job). All organisations, people and documents in this repository are synthetic.

## What it does, in one example

Four suppliers bid for a three-year data platform. Supplier D looks cheapest at £145,000, but its migration price is "to be confirmed". DecisionProof refuses to name a winner and says why: D beats A only if migration is under £5,000. It drafts one question to D, the buyer approves it, D replies £7,500 in the sandbox inbox, and the decision becomes "Verified recommendation: Supplier A, £2,500 below Supplier D". The approver awards it, and the steps are recorded in a hash-chained audit log.

None of these results are hardcoded. They are computed from the five files in `demo/suppliers`, and you can type any value for D's migration and watch the decision move. A buyer can also upload their own quotes.

## How it avoids hallucination

No language model produces a number that drives the decision. A cost counts only when its clause states one firm price for one named cost; ranges, unit rates, conditions and partial terms become clarification questions. Every counted figure must be found at its cited location, and an independent challenger reads every sentence of each supplier's documents and holds the result when it finds a price the totals do not account for, an amount it cannot read, or wording that qualifies the offer. It works from patterns, so wording it does not know can still pass. It does not check that a supplier meets your requirements; a person records that, and until then results say they compare cost only. Missing costs stay unknown, never zero, and no winner is named while one of them could change it. Instructions hidden in a document are recorded and never obeyed.

## What the results do not show

- The review agent has never run with a real model.
- The 60 frozen comparison cases were written by Claude, have not yet been checked by a person, and have not been scored.
- The older scenario sets were used to improve the engine, so later runs on them do not measure new wording. First runs on unseen wording matched far less often: see [docs/EVALUATION_RESULTS.md](docs/EVALUATION_RESULTS.md).
- On the first run of 100 new synthetic clauses, 2 of 14 verified recommendations were wrong. The rules were then fixed, so that set no longer tests unseen wording.
- Nothing has been tried on real supplier documents or with a real buyer.
- Future AGI evaluations have not been run. Trace export was accepted by Future AGI for one rule-only run, with no model spans.

## Omega agent

[omega-agent](omega-agent/README.md) runs the whole job from a folder of quotations, and carries on after being stopped. It cannot approve or award. It has been tested with a stand-in model only.

## Before you approve

The decision screen has a set of checks that use no model: what has and has not been verified, how far costs would have to move to change the winner, and where to negotiate. Each sentence of an explanation is also checked against the figures it rests on, which catches swapped suppliers and reversed thresholds that the local Future AGI faithfulness score did not.

## The contract terms agent (built, never run with a real model)

On request, a model reads each supplier's documents and lists liability, renewal, notice, termination, exit fee and price increase clauses, each quoted from its source. Code refuses a quotation that is not there. It is advisory and changes no total or recommendation.

## The review agent (built, never run with a real model)

With `DP_AGENT=1` and a Claude API key, a tool-using agent reads the passages after the rules have run. It can note a possible price, draft a question or hold a result for a person. It cannot change a figure or name a winner. It is off by default, and it has only been tested against scripted stand-ins: **no live model call has been made**, so nothing here shows how well it works. `evaluations/compare.py` is ready to compare a single prompt, the rules and rules with the agent on 60 frozen cases; that comparison has not been run.

## Repository layout

```
apps/web          Next.js interface          apps/api        FastAPI workflow, gates, audit, tracing
agents/           requirements, extraction, verification, challenger, clarification
packages/         evidence-engine, financial-engine, decision-engine, ui
evaluations/      labelled scenarios, runner, Future AGI evaluator, results
demo/             synthetic supplier documents
infrastructure/   Dockerfiles            tests/          pytest and Playwright        docs/
```

## Install and use

All install, usage and test steps are in [SETUP.md](SETUP.md).

Evaluation results are in [docs/EVALUATION_RESULTS.md](docs/EVALUATION_RESULTS.md).

## Future AGI

Set `FI_API_KEY` and `FI_SECRET_KEY` and every run is traced with Future AGI traceAI (agent, tool, guardrail and LLM spans). Without keys, spans are still recorded locally and shown on the Agent trace screen. Evaluation uses Future AGI `ai-evaluation` (local engine). On 23 December 2026 one rule-only demonstration run exported 44 spans and Future AGI's collector accepted them. The owner confirmed the run appears in the dashboard. No cloud evaluation has been run. See [docs/FUTURE_AGI_INTEGRATION.md](docs/FUTURE_AGI_INTEGRATION.md).

## Documents

| Topic | File |
| --- | --- |
| Architecture | [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) |
| Decision engine | [docs/DECISION_ENGINE.md](docs/DECISION_ENGINE.md) |
| Workflow and approval gates | [docs/AGENT_WORKFLOWS.md](docs/AGENT_WORKFLOWS.md) |
| Data model | [docs/DATA_MODEL.md](docs/DATA_MODEL.md) |
| API | [docs/API_DOCUMENTATION.md](docs/API_DOCUMENTATION.md) (live OpenAPI at `/api/docs`) |
| Design system | [docs/DESIGN_SYSTEM.md](docs/DESIGN_SYSTEM.md) |
| Security and privacy | [docs/SECURITY.md](docs/SECURITY.md), [docs/PRIVACY.md](docs/PRIVACY.md) |
| Evaluation | [docs/EVALUATION_METHODOLOGY.md](docs/EVALUATION_METHODOLOGY.md), [docs/EVALUATION_RESULTS.md](docs/EVALUATION_RESULTS.md) |
| Start-here walkthrough | [docs/FIRST_PURCHASE.md](docs/FIRST_PURCHASE.md) |
| Commercial replay checks | [docs/COMMERCIAL_REPLAY.md](docs/COMMERCIAL_REPLAY.md) |
| Deployment | [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) |
| Future AGI tracing | [docs/FUTURE_AGI_INTEGRATION.md](docs/FUTURE_AGI_INTEGRATION.md) |

## Licence

Copyright (c) 2026 Masthan Mohammed. Licensed under the GNU Affero General Public License, version 3 only (AGPL-3.0-only): see [LICENSE](LICENSE). The PDF library PyMuPDF is used under the same licence.

If you change DecisionProof and let others use it over a network, section 13 of the licence requires you to offer them the source of your version.
