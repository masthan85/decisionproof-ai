# Frozen commercial challenge

Run `python evaluations/blind_run.py --offline > /tmp/replay.json` from the root. The offline option replaces only tracing. The production reader and orchestrator consume text quotations. Neither the web application nor the database, optional model and hosted integrations are part of the measurement.

The independently authored 132 rows vary 33 templates across four currencies and four contract lengths. Industry is a label, not a separate domain validation. Each case fixes the three other suppliers at £150,000, £176,000 and £154,000. D has £145,000 plus the migration clause. Reference totals use the dated demo exchange rates and half-up rounding to GBP pence. The independent labels specify either a determinate migration total in source currency or an unresolved amount. After inspection or tuning these rows are regression cases, not unseen evidence.

The initial diagnostic (`blind_unrounded.json`) scored 54/132 because the harness compared unrounded engine values to rounded targets. Correcting the scorer to compare both in pence, without changing the baseline engine, gave 72/132 (`blind_before.json`). Preserve both. The latter is the comparable baseline.

Counts are numerator and denominator. Correct means matching winner and total, or an unresolved cost with no winner. A positive is a complete price. Abstention counts no winner on ambiguous bids. The false positive and negative rates measure cost completeness independently of ranking. Incorrect verified counts errors within verified recommendations only. Reversal tests a pair of independent analyses with opposite expected winners, not persisted history. Clarification relevance measures the proportion of questions marked for asking that target the right supplier and category for an unresolved case. The semantic citation proxy requires the correct complete total and a passed migration citation found in the input. It is not an independent human assessment of semantic entailment.

Recovery requires initial abstention with incomplete cost followed by a correct result when a separate £7,500 clarification is added with migration context. Latency is wall time for a single four-bid read and analysis, excluding recovery and reversal. Crashes count against overall correctness and are recorded per row. Other rates use completed rows. Model cost is zero because no model ran. External tool failures are unmeasured. Neither constitutes evidence of hosted model performance.

## Subsequent runs

See [remediation report](../../docs/reviews/REMEDIATION.md). Use --dataset audit100 for the separate 100-clause audit. The current default requires firm prices and uses version 2 for supplier replies. Use --budget for provisional costs and --same-version to reproduce the older version policy. JSON names distinguish baseline, first repair, budget refinement (blind_after), firm-only policy (blind_award) and newer replies (blind_final). Each first run preceded tuning on that dataset.
