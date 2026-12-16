# Procurement rehearsal

After `make setup`, use the following commands from the repository root.

| Command | Purpose |
| --- | --- |
| `.venv/bin/python evaluations/persona_lab.py engine` | Eight independent decisions on the mixed-format quotes. SQLite stores the personas and results and reopens them for verification. No HTTP, model or trace export. |
| `.venv/bin/python evaluations/persona_lab.py test` | Three automated API journeys with seven separate demo sessions per tender. |
| `.venv/bin/python evaluations/persona_lab.py api` | Start the local backend on port 8000 instead of make api. Run make web separately. |

Each command uses a new temporary directory. The API uses its own SQLite database, uploads and document key. Normal exit removes the directory. Use synthetic data only. Demo sign-in lets anyone with access select a role. Keep it local.

1. As Priya Shah, reset the demo, approve criteria and RFQ and load the four bids. Send the migration question to D.
2. Check A, B and C have empty inboxes. As D, reply “Migration: £3,000 per office”. Daniel Okafor should be unable to approve a winner while the office count is unknown.
3. As Priya, send the follow-up. As D, reply “Migration: £3,000 per office for 3 offices”. Daniel should see A at £150,000 ahead of D at £154,000. Approve the current version.
4. As Ruth Ellison, review the two replies and verify the audit chain. Repeat on a fresh tender with a £3,000 flat fee or £5,000 tie.

The automated API journeys are acceptance criteria pending execution. The engine replay alone does not validate role permissions or multi-turn handling.
