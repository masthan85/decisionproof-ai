# Innovation

1. **The deciding number.** Most tools give a ranking. DecisionProof gives the figure that would overturn it ("D beats A only if migration is under £5,000; at £5,000 they tie") and lets anyone test it live. This turns "the AI says A" into a question a person can check with one phone call.
2. **Refusal as a feature.** "Insufficient evidence", "Conflicting evidence", "Human review required" and "Decision sensitive" are first-class outcomes with a next action, not error messages.
3. **Provenance gate.** A citation is not trusted because it exists. The gate re-opens the source at the cited page, cell or paragraph and checks the amount is there. In the evaluation, 2,248 of 2,248 priced figures passed.
4. **Value-of-information questioning.** Questions are drafted only for gaps that can change the winner, ranked by how close the decision is, and each says why it is being asked.
5. **Scoped replies.** A supplier's answer can only update the cost it was asked about; anything else is reported, not applied. This came from a real defect found in testing (D-002).
6. **Version-bound approval.** The approver approves a numbered decision version; if anything changed since they opened it, the approval is refused.
7. **Honest evaluation.** Ground truth is computed independently of the engine, a second held-out set was written after the first run, and every change made after seeing results is disclosed.
