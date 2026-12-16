# DecisionProof AI | Independent readiness review

**Baseline** GitHub main at `a07a60c6f6d08256e7da1a8fdc6ee3b40f680586e79367e28faee26c024e65d0`. Static review of service code and project evidence against the owner's 19-section master brief. Subsequent changes require retesting. No live service, browser, database or installation result is claimed by this reviewer.

**Release decision** Keep the repository private. Recheck the following before presentation and before any real supplier data is used.

## Controls requiring attention

1. **Approval validity, high priority.** In `apps/api/app/api.py` the upload endpoint calls `add_document` only. In `workflow.py` the award becomes stale only during a later analysis when the snapshot changes. Editing approved criteria also clears the criteria hash without immediately invalidating the recommendation. Bind the award to a versioned evidence and criteria fingerprint. Block approval whenever inputs have changed, including the interval before recalculation. Test upload, criteria edit, reapproval, unreadable evidence and an unchanged duplicate separately.
2. **Concurrency, high priority.** The conditional award update protects against two awards for one version. It does not establish transaction ordering against concurrent input changes. Analysis assigns the next version from the previous read. The DecisionVersion mapping shows no composite uniqueness guarantee for event and version. Verify migrations, serialise changes per event or use a compare-and-swap revision and database uniqueness. Run two independent transaction tests for simultaneous analysis, supplier replies and approval against new evidence. Require one accepted state transition and a clear conflict response for the losing request.
3. **Deletion and retention.** The deletion path removes related records, keeps audit data and omits trace rows. It requests file deletion before database commit and suppresses filesystem errors. A successful API response cannot demonstrate erasure. Use committed deletion jobs with retries and explicit failure reporting. Test rollback, permission failure and deletion completion. Specify the retention policy for audit metadata, trace attributes and external copies separately.
4. **Encryption and privacy.** Tink seals new files with workspace, event and digest as associated data. The reader also accepts historical plaintext paths. Extracted document text, analysis snapshots and reply text remain in the database. Verify database encryption, key separation, backup recovery and historical migration before using real records. Trace retrieval checks event ownership or restricts the list to workspace events. Verify tenant isolation with distinct workspaces. The privacy statement that nothing leaves without a model key overlooks separately configured trace export. Mask document names and user-supplied attributes before export.
5. **Human decisions.** An override selects a supplier with a reason. Show unresolved findings alongside the override in the audit trail and exported report. Preserve the machine verdict. Demonstration role selection remains unsuitable for authenticating real users.

## Master brief coverage at baseline

| Section | Evidence and remaining action |
|---|---|
| Repository instructions | AGENTS, progress and design records present. Design record cites 5.0.0 at 31b2618. Verify full history and dependency licences before release. |
| 1 Product identity | Submission pack and README identify the product. Confirm consistent tagline in the live build. |
| 2 Competition objectives | Track, reliability and demo addressed. Collect a real buyer's assessment of value with permission. |
| 3 Delivery priorities | Prioritise correctness, clarification and verified evidence over optional features. |
| 4 Mandatory references | Reconcile the final competition guide, SDK versions and author research at submission. |
| 5 Differentiation | Original competitor summary lacks completed primary-source verification. Avoid uniqueness claims. |
| 6 Target users | Role gates and simulated identities present. Verify buyer, supplier, approver and auditor journeys independently. |
| 7 Four-bid scenario | Test the unknown, penny boundaries, tie and changed winner with actual mixed-format documents. |
| 8 Business workflow | Workflow covers criteria, RFQ, documents, analysis, sensitivity, replies, replay and approval. Resolve validity issues above. Sample exported reports and confirm mandatory exclusions take precedence over scoring. |
| 9 Future AGI | Local instrumentation documented. Require actual trace export, a scored failure and retest, model baseline and honest held-out denominators. |
| 10 Screens | Combined interface documented. Repeat all critical journeys against the final revision. |
| 11 Design | Focus and width checks reported. Extend screenshots beyond sign-in to the decision and evidence screens. Verify keyboard operation, screen reader and contrast. |
| 12 Architecture | Modular API, engines and web application. Verify clean setup and container orchestration independently. |
| 13 Security and privacy | See control findings above. Restrict the demo to synthetic records. |
| 14 Engineering lifecycle | Progress and review records present. Require per-fix evidence and a clean-clone rerun. |
| 15 Testing | TEST_REPORT documents 101 backend tests and 10 browser passes with 2 skips. RELEASE_CHECKLIST still quotes 58 and 6. AGENTS references 160 evaluation scenarios. Reconcile against fresh logs. Firefox, WebKit, scanned OCR and Compose remain unverified here. |
| 16 Demo | Time a reset and replay under three minutes. Label supplier simulation and offline traces clearly. |
| 17 Deliverables | Product, architecture, data, API, workflow, evidence, design, operations, test and submission documents located. Validate setup files, assets, licence and generated artefacts in a clean checkout. |
| 18 Submission materials | Description, abstract, demo script, judges' questions, roadmap and prior-work disclosure documented. Verify video, storyboard and actual platform screenshots before submission. |
| 19 Done criteria | Open. Do not declare release readiness until blocker retests, disclosed integration gaps and publication approval are recorded. |
