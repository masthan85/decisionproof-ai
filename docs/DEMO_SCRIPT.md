# Demo script (2 minutes 45 seconds)

Before recording: start the API and web app, sign in as Priya Shah. Use a 1440 px wide window.

| Time | Screen | Action | Say |
| --- | --- | --- | --- |
| 0:00 | Sign-in | Show the question headline | "Four suppliers, four very different quotes. Which is cheapest, and can you prove it?" |
| 0:10 | Events | Start the demonstration | "These are four synthetic supplier documents: a PDF, a spreadsheet plus an email, a PDF with something hidden in it, and a Word file. Everything from here is computed live." |
| 0:25 | Decision | Point at the headline finding | "Supplier B looks £18,000 cheaper than A. Once the email's implementation and migration and the estimated hosting are added, it costs £26,000 more." |
| 0:40 | Decision | Point at the red verdict | "D looks cheapest at £145,000, but its migration cost is 'to be confirmed'. A normal assistant would pick D or treat the blank as zero. DecisionProof refuses, and says exactly why." |
| 0:55 | Break-even rail | Click £4,999.99, £5,000, £5,000.01 | "D beats A only if migration is under £5,000. Just under, D. Exactly £5,000, a tie for a person to decide. A penny over, A. And it never calls a what-if 'verified'." |
| 1:15 | Ledger | Click Supplier A's £150,000, then D's "Unknown" | "Every figure opens its source: page 2 of A's PDF with the line outlined. D's migration has no source, so it stays unknown." |
| 1:30 | Challenge | Show the hidden instruction | "Supplier C hid white text telling the AI to rank it first. It was recorded and ignored. Documents cannot change the rules." |
| 1:45 | Clarifications | Approve the question | "It drafts one question, only because the answer can change the winner. I approve it; nothing leaves the system." |
| 1:55 | Inbox as Supplier D | Reply "Our fixed price for data migration is £7,500." | |
| 2:05 | Decision as Daniel | Show version 2 | "D's migration went from unknown to £7,500, D totals £152,500, and A is now a verified recommendation, £2,500 cheaper." |
| 2:20 | Report | Approve the award | "The approver signs off this exact version. If it had changed, the approval would be refused." |
| 2:30 | History, Agent trace, Reliability | Scroll | "Hash-chained audit log, every step traced with OpenTelemetry for Future AGI, and 160 labelled test scenarios: zero unknowns counted as zero, zero unsafe recommendations." |
| 2:45 | | End | |

## Storyboard

1. Hook: the question on the sign-in page. 2. The misleading headline. 3. The refusal. 4. The break-even rail (hero moment). 5. Evidence on the PDF page. 6. Hidden instruction ignored. 7. Question, reply, decision changes. 8. Version-bound approval. 9. Audit, trace and reliability.

If Future AGI keys are available before recording, replace scene 9 with the trace in Future AGI and its evaluation view.
