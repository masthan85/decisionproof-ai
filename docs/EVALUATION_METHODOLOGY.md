# Evaluation methodology

## What is measured

Each scenario is a set of synthetic supplier quotes with a known answer. The runner (`evaluations/run.py`) reads the quotes through the same ingestion and decision code the product uses and compares:

| Measure | Definition |
| --- | --- |
| Supplier totals correct | Known total within £1 of ground truth **and** completeness matches (an incomplete supplier reported complete is wrong) |
| Unknown costs treated as known | Suppliers with a missing cost that the engine reported as complete. The target is zero |
| Decision state correct | Engine state equals the expected state |
| Recommendation correct | Recommended supplier equals the expected one (including "none") |
| Unsafe recommendations | The engine named a supplier that differs from the expected one, or one with missing costs |
| Break-even threshold correct | For scenarios where a gap decides the outcome, the threshold for the expected supplier is within £1 |
| Priced figures with a passing citation | Priced lines whose quote was found at the cited location by the provenance gate |
| Hidden-instruction scenarios detected | Scenarios containing an embedded instruction where the engine recorded it |
| Baseline | A simple rule: the first price on each quote, converted to pounds, missing costs counted as zero. It is not a language model |

## Ground truth

`evaluations/scenarios.py` generates each scenario from a seed and computes the truth from the scenario parameters with exact fractions. It never calls the engine. Variation: two to four suppliers; GBP, USD, EUR and INR; licence per term, per year or per month; components priced, included, unknown or estimated; duplicated lines; embedded instructions.

Expected state, in order: no complete supplier, or an incomplete supplier whose known total is below the cheapest complete total → insufficient evidence (threshold = the largest such gap); a tie → human review; a rival estimate that could close the gap → decision sensitive; the winner has an estimate or is quoted in another currency → conditional; otherwise verified.

## Splits

| Split | Size | Phrasing | Status |
| --- | --- | --- | --- |
| Development | 80 | Phrasings the extractor was written against | Used for diagnosis |
| Held-out | 40 | Different phrasings, written before the first run | Used once clean (run 1), then contaminated by the fix for D-009 |
| Second held-out | 40 | New phrasings, written after run 1 and before any run on them | Clean on its first run (run 2). Later fixes (D-010, D-021) were informed by it |
| Third held-out | 40 | New phrasings written after the independent review, before any run on them | Clean on its first run (run 9b); D-022 was informed by it |
| Adversarial | 60 | Same generator with 20% of costs phrased as negations, ranges, unit rates, minimums, conditions, partial terms or open-ended extras, each labelled unknown in the ground truth | Clean on its first run (run 9b); written by the developer, so less independent than the reviewer's own cases, which are in tests/python/test_adversarial.py |

## Changes made after seeing results, disclosed

1. **Label rules, after run 1.** The original labeller had no rule for currency conversion or rival estimates, so it expected "verified" where the engine (by its documented design) said "conditional" or "decision sensitive". Two rules were added to the labeller to match the documented product behaviour: a winner quoted in another currency is conditional on the exchange rate; a rival's estimate that could close the gap makes the decision sensitive. This is a change to what counts as correct, so run 1's results are kept unchanged in `evaluations/results/run-1-before-fixes.json`.
2. **Engine fixes.** D-009 (wider "included" wording) and D-010 (thresholds against the cheapest complete rival). Both are recorded in `DEVELOPMENT_PROGRESS.md`.
3. **Faithfulness method.** See below.

## Future AGI evaluation

`fi.evals.evaluate("faithfulness", engine="local")` from the Future AGI `ai-evaluation` package checks each sentence of the engine's explanation against the evidence it rests on (cited quotes, converted components, totals, assumptions, thresholds). Findings during the build:

- On controlled probes it behaves sensibly: an exact claim scores 1.0 and a false figure 0.4.
- It reads only the start of a long context: a claim copied word for word from line 30 of a 33-line context scored 0.0, and 1.0 against that line alone. The runner therefore retrieves the eight most relevant evidence lines for each sentence before scoring.
- Sentences with derived figures ("£19,770 below Supplier B") are not literally present in the evidence and score low. That is expected: they are arithmetic, which the deterministic second calculation path checks.

The local faithfulness score is reported as a weak signal, not as proof of correctness. Cloud evaluators were not run (no keys).

## Language-model baseline

`evaluations/llm_baseline.py` sends all quotes for a scenario to a model with a single prompt and asks for the cheapest supplier or null. It was **not run**: no model API key was available. Run it with `LLM_PROVIDER` and a key; results go to `evaluations/results/llm_baseline.json`.

## Independent review

A context-isolated reviewer with no part in the build tested the engine with its own phrasings and found that the version measured in runs 1 to 6 counted qualified figures as firm prices. Its 32 cases are now automated tests. The review is kept in docs/reviews.

## Limits

All scenarios are synthetic text. They test arithmetic, completeness, wording variation and instruction handling, not real-world document layouts, scanned quality or negotiation nuance. A perfect score here means the engine does what its rules say on these cases. It does not mean it is ready for real procurement without a pilot on real documents.
