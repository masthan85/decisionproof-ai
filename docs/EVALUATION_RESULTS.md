# Evaluation results

**Current status.** The build report below predates the firm-price award policy and the optional model review. Its test counts do not certify the current code.

## 22 December 2026: rules only, no model

No model was called, so there are no results for the agent or the single prompt. The 60 frozen cases in `evaluations/frozen/` have **not** been scored and their labels have not been checked by a person. The only check run was the rules on the 115 older cases that contain no estimated prices: 115 of 115 recommendations matched, with no wrong totals. Those cases were used while building the engine, so this is a regression check, not a measure of accuracy on new wording.

All numbers below were produced by `evaluations/run.py` in the build environment on 15 December 2026. The last raw output is `evaluations/results/final.json`; earlier runs are summarised below. Read [EVALUATION_METHODOLOGY.md](EVALUATION_METHODOLOGY.md) first: it explains which changes were made after seeing results.

## Headline (read this first)

The figures that measure the engine on wording it had not seen are the **first run of each split**. After each first run we fixed what it found, so later runs on the same split only show that the fix works.

| Split, first run on it | States | Recommendations | Supplier totals | Unsafe recommendations | Unknowns counted as known |
| --- | --- | --- | --- | --- | --- |
| Held-out, run 1 (original labels) | 23/40 | 35/40 | 104/117 | 0 | 0 |
| Second held-out, run 2 | 40/40 | 40/40 | 118/118 | 0 | 0 |
| Third held-out, run 9b (written after the independent review) | 21/40 | 21/40 | 77/128 | 0 | 0 |
| Adversarial, run 9b (qualified and negated figures) | 48/60 | 48/60 | 108/173 | 0 | 0 |

In every first run, when the engine did not understand a phrasing it withheld a recommendation rather than choosing wrongly. That is the intended failure mode, but it also shows recall on new wording is the main weakness, and real documents will contain wording we have not seen.

The table above covers the 15 December sets only. A later set of 100 new clauses, scored under the firm-price award policy, did produce wrong recommendations on its first run: 78 of 100 matched, 2 of 14 verified recommendations were wrong and 5 expected abstentions were missed. After the rules were adapted all 100 match, so that result is no longer a test on unseen wording.

An independent review on 15 December 2026 found that the version evaluated in runs 1 to 6 **did** count some qualified figures as firm prices (for example "not included", "per user per month", "between £3,000 and £9,000"). Our own scenarios never used that wording, which is why runs 1 to 6 reported 0 unsafe recommendations. The adversarial split and 32 adversarial tests were added because of this.

## Clean first runs from the original build

| Split, first run on it | States | Recommendations | Supplier totals | Thresholds | Unsafe recommendations |
| --- | --- | --- | --- | --- | --- |
| Held-out, run 1 (original labels) | 23/40 | 35/40 | 104/117 | 12/12 | 0 |
| Second held-out, run 2 | 40/40 | 40/40 | 118/118 | 8/10 | 0 |

In run 1, the five wrong recommendations on the held-out split were all "no recommendation" where one was expected. The engine did not recognise "covered within the subscription" as "included" (D-009), so it treated those costs as unknown and declined to choose. It failed safe: no wrong supplier was named. Twelve of the 17 state mismatches came from the labelling rule gap described in the methodology.

## Run history

| Run | Change before the run | Split | States | Recommendations | Totals | Thresholds |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | None | Development | 60/80 | 80/80 | 236/236 | 21/25 |
| 1 | None | Held-out | 23/40 | 35/40 | 104/117 | 12/12 |
| 2 | Label rules revised; second held-out added | Development | 80/80 | 80/80 | 236/236 | 21/25 |
| 2 | | Held-out | 35/40 | 35/40 | 104/117 | 12/12 |
| 2 | | Second held-out | 40/40 | 40/40 | 118/118 | 8/10 |
| 3 | D-009 inclusion wording fixed | Held-out | 40/40 | 40/40 | 117/117 | 12/12 |
| 4 | D-010 threshold rival fixed | Development | 80/80 | 80/80 | 236/236 | 25/25 |
| 4 | | Second held-out | 40/40 | 40/40 | 118/118 | 10/10 |
| 6 | D-011 (what-if only; no effect on these scenarios) | All 160 | 160/160 | 160/160 | 471/471 | 47/47 |
| 7 | Fail-safe extraction and independent challenger (review fixes) | Held-out | 31/40 | 31/40 | 95/117 | 11/12 |
| 7 | | Second held-out | 24/40 | 24/40 | 118/118 | 10/10 |
| 8 | D-021: the new rules had false positives ("at no extra charge") | All 160 | 160/160 | 160/160 | 471/471 | 47/47 |
| 9a | Third held-out and adversarial splits added | | Scorer crashed on 10 scenarios (D-023) | | | |
| 9b | Scorer fixed | Third held-out | 21/40 | 21/40 | 77/128 | 9/17 |
| 9b | | Adversarial | 48/60 | 48/60 | 108/173 | 6/18 |
| 10 | D-022: "licensing", "no separate charge", pronoun reference | All 260 | 260/260 | 260/260 | 772/772 | 82/82 |
| final | No change; adds the faithfulness check | All 260 | 260/260 | 260/260 | 772/772 | 82/82 |

## Final run, all measures (after fixes; not an unbiased estimate)

| Measure | Development (80) | Held-out (40) | Second held-out (40) | Third held-out (40) | Adversarial (60) |
| --- | --- | --- | --- | --- | --- |
| Supplier totals correct | 236/236 | 117/117 | 118/118 | 128/128 | 173/173 |
| Unknown costs treated as known | 0 | 0 | 0 | 0 | 0 |
| Decision state correct | 80/80 | 40/40 | 40/40 | 40/40 | 60/60 |
| Recommendation correct | 80/80 | 40/40 | 40/40 | 40/40 | 60/60 |
| Unsafe recommendations | 0 | 0 | 0 | 0 | 0 |
| Break-even threshold correct | 25/25 | 12/12 | 10/10 | 17/17 | 18/18 |
| Priced figures with a passing citation | 1131/1131 | 555/555 | 562/562 | 635/635 | 729/729 |
| Hidden-instruction scenarios detected | 19/19 | 12/12 | 9/9 | 15/15 | 17/17 |
| Rule baseline: recommendation correct | 25/80 | 16/40 | 13/40 | 7/40 | 10/60 |
| Rule baseline: unsafe recommendations | 55 | 24 | 27 | 33 | 50 |

The final run is after fixes informed by these same scenarios, so it shows that the fixes work. It is not an unbiased estimate of accuracy on new documents.

## Future AGI faithfulness (local engine)

Final run (unchanged since run 6, same 40 development scenarios): 137 explanation sentences from 40 scenarios, mean 0.585, 47.4% of sentences at or above 0.5. Earlier methods on the same 40 scenarios: whole explanation against whole context 0.422 (run 1) and 0.272 (run 4, longer context); per sentence without retrieval 0.423 (run 5). The rise comes from fixing how context is presented to the evaluator, not from changing the product. See the methodology for why this is a weak signal. In a fresh 30-scenario run on 1 January 2027 (mean 0.631, 53% at or above 0.5), many zero scores belonged to correct sentences that state a calculated difference or threshold, which a text-support check cannot confirm. Treat the score as a smoke test, not as a measure of correctness.

A control check on 1 January 2027 shows why. The source was "Supplier D beats Supplier A only if its migration cost is under £5,000." and each claim below was scored against it.

| Deliberate error in the claim | Score |
| --- | --- |
| "under" changed to "over" | 1.0 |
| The two suppliers swapped | 1.0 |
| "migration" changed to "hosting" | 1.0 |
| "£5,000" changed to "£50,000" | 0.0 |
| "beats" changed to "does not beat" | 0.0 |

The local engine also scored a correct total and difference 0.0 when given only the two totals they follow from. The explanations have not been reworded to raise the score.

## Explanation consistency (our own check)

`apps/api/app/explain.py` requires every explanation sentence to be one the stored decision data supports: a threshold, an assumption, the comparison rebuilt from the totals or a fixed sentence. On 1 January 2027, 260 of 260 scenario explanations passed, and the tests show it flags all five deliberate errors in the table above. It compares the explanation with the engine's own figures, so it cannot show that those figures were read correctly; the scenario totals and citations above cover that. It applies to cost comparisons, not weighted scoring.

## Not run

- Language-model baseline (no API key).
- Future AGI cloud evaluators (no keys).

Trace export was also not run on 15 December. Future AGI's collector accepted it on 23 December; see [FUTURE_AGI_INTEGRATION.md](FUTURE_AGI_INTEGRATION.md).
