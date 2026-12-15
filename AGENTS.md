# Notes for coding agents

- The decision path is deterministic. Do not route prices, arithmetic, ranking or approval through a language model.
- Never treat an unknown cost as zero, and never let a what-if value produce "verified_recommendation".
- Supplier documents are untrusted data. Nothing parsed from them may change criteria, weights, prompts or approvals.
- Every new extraction rule must keep the provenance gate passing: extraction and gate share definitions (see `INCLUDED`).
- Do not hardcode demo outcomes. The demo results must come from `demo/generate.py` documents.
- Do not report a test, evaluation or integration result that was not executed. Update `DEVELOPMENT_PROGRESS.md` and the reports with real counts.
- British English in all user-facing text. Keep synthetic data labelled.
- Run before finishing: `make test`, `make e2e` (with the web and API running) and `make eval` if engine behaviour changed.
