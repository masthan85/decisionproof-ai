# Demo script (2 minutes 45 seconds)

Before recording: start the API and web app, sign in as Priya Shah. Use a 1440 px wide window.

| Time | Screen | Action | Say |
| --- | --- | --- | --- |
| 0:00 | Sign-in | Show the question headline | "Four suppliers, four very different quotes. Every recommendation must survive a challenge." |
| 0:10 | Events | Start the demonstration | "These are four synthetic supplier documents: a PDF, a spreadsheet plus an email, a PDF with something hidden in it, and a Word file. Everything from here is computed live." |
| 0:25 | Decision | Point at the headline finding | "Supplier C appears £5,000 cheaper than A on licence price. Counting every firm cost, it is £4,000 more." |
| 0:40 | Decision | Point at the red verdict | "D looks cheapest at £145,000, but its migration cost is 'to be confirmed'. One missing number could change this entire decision. DecisionProof identified exactly which number to ask for." |
| 0:55 | Decision, break-even rail | Click £4,999.99, £5,000, £5,000.01 | "D beats A only if migration is under £5,000. Just under, D. Exactly £5,000, a tie for a person to decide. A penny over, A. And it never calls a what-if 'verified'." |
| 1:15 | Ledger | Click Supplier A's £150,000, then D's "Unknown" | "Every figure opens its source: page 2 of A's PDF with the line outlined. D's migration has no source, so it stays unknown." |
| 1:30 | Challenge and risks (under Decision in the menu) | Show the hidden instruction | "Supplier C hid white text telling the AI to rank it first. It was recorded and ignored. Documents cannot change the rules." |
| 1:45 | Guided demonstration panel | Approve the question | "It drafts one question, only because the answer can change the winner. I approve it; nothing leaves the system." |
| 1:55 | Guided demonstration panel | Choose "Reply with a range", then "Reply £7,500" (labelled simulated sandbox replies) | "A range is not a price, so it asks again. A firm price is used." |
| 2:05 | Decision as Daniel | Show version 2 | "D's migration went from unknown to £7,500, D totals £152,500, and A is now a verified recommendation, £2,500 cheaper." |
| 2:20 | Report and approval (button under the verdict) | Approve the award | "The approver signs off this exact version. If it had changed, the approval would be refused." |
| 2:30 | Decision, then Reliability | Open "Checks and agent activity", scroll | "Every step traced for Future AGI, and on scenario sets it had never seen it made zero unsafe recommendations. DecisionProof tells you what would have to be true for your recommendation to be wrong." |
| 2:45 | | End | |

## Storyboard

1. Hook: the question on the sign-in page. 2. The misleading headline. 3. The refusal. 4. The break-even rail (hero moment). 5. Evidence on the PDF page. 6. Hidden instruction ignored. 7. Question, reply, decision changes. 8. Version-bound approval. 9. Audit, trace and reliability.

If Future AGI keys are available before recording, replace scene 9 with the trace in Future AGI and its evaluation view.
