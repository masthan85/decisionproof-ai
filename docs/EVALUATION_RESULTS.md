# Evaluation results

All numbers below were produced by `evaluations/run.py` in the build environment on 15 December 2026. Raw outputs are in `evaluations/results/`. Read [EVALUATION_METHODOLOGY.md](EVALUATION_METHODOLOGY.md) first: it explains which changes were made after seeing results.

## Clean first runs (the numbers to quote)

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
| final | D-011 (what-if only; no effect on these scenarios) | All 160 | 160/160 | 160/160 | 471/471 | 47/47 |

## Final run, all measures

| Measure | Development (80) | Held-out (40) | Second held-out (40) |
| --- | --- | --- | --- |
| Supplier totals correct | 236/236 | 117/117 | 118/118 |
| Unknown costs treated as known | 0 | 0 | 0 |
| Decision state correct | 80/80 | 40/40 | 40/40 |
| Recommendation correct | 80/80 | 40/40 | 40/40 |
| Unsafe recommendations | 0 | 0 | 0 |
| Break-even threshold correct | 25/25 | 12/12 | 10/10 |
| Priced figures with a passing citation | 1131/1131 | 555/555 | 562/562 |
| Hidden-instruction scenarios detected | 19/19 | 12/12 | 9/9 |
| Rule baseline: recommendation correct | 25/80 | 16/40 | 13/40 |
| Rule baseline: unsafe recommendations | 55 | 24 | 27 |

The final run is after fixes informed by these same scenarios, so it shows that the fixes work. It is not an unbiased estimate of accuracy on new documents.

## Future AGI faithfulness (local engine)

Final run: 137 explanation sentences from 40 scenarios, mean 0.585, 47.4% of sentences at or above 0.5. Earlier methods on the same 40 scenarios: whole explanation against whole context 0.422 (run 1) and 0.272 (run 4, longer context); per sentence without retrieval 0.423 (run 5). The rise comes from fixing how context is presented to the evaluator, not from changing the product. See the methodology for why this is a weak signal.

## Not run

- Language-model baseline (no API key).
- Future AGI cloud evaluators and trace export (no keys).
