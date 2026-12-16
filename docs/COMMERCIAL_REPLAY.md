# Commercial decision replay

After setting up the repository, run `python evaluations/commercial.py` in the project environment before running the Reliability browser test. The Windows local copy also has Run commercial checks.cmd. Refresh Reliability after each run. A failing score causes a non-zero exit after writing the report. The API serves the last complete report to buyers, approvers and auditors only.

The 31 regression cases use one synthetic four-bid tender, with 16 uploaded-quote variants and 15 responses. Each trial runs independently. The seven original results come from evaluations/review/mixed_before.txt. They are historical observations, not a fresh run of the old engine. Median and nearest-rank p95 cover document preparation through decision, excluding scoring and trace flush. A crash fails the row. Incorrect verified counts a verified decision failing any check. Abstention requires no winner and the expected decision state.

## Future AGI

The run disables cloud credentials and model use. For an optional dashboard experiment, review your allowance and import only evaluations/results/commercial.csv as synthetic data. Create a Python code evaluation using evaluations/commercial_score.py and map input, output and expected by name. The JSON money fields use integer GBP pence. Check five fields against the independent labels, including a null migration cost when unresolved. Inspect any failing rows. Local results are not proof of cloud execution.

Trace spans with an event ID carry session.id for grouping related requests. The default random signing key rotates on process restart. To maintain grouping across workers, configure a strong private DP_SESSION_SECRET shared only within one database deployment. Use a new secret after resetting the database. Grouping does not anonymise other trace attributes. Use synthetic data only for demo exports. Confirm actual receipt in Future AGI.

The persona API tests exercise scripted handoffs. No AI-generated personas or model cost measurements are claimed.
