# DecisionProof | Research and judging review

15 December 2026. Independent desk review of published materials. These sources establish described capabilities, not adoption, performance, customer savings or the absence of competing features. No accounts were opened and no paid products were tested.

## Evidence from twelve alternatives

| First-party source | Relevant overlap and implications |
|---|---|
| [DeepStream](https://www.deep.stream/downloadable-resources/three-quotes-levelled) | Normalises bids, cites source lines and drafts clarifications. Closest documented overlap. |
| [Proceny](https://proceny.com/blog/compare-quotes-price-breaks-moq) | Compares order costs with price breaks and minimum quantities. Test missing volume before ranking. |
| [Waybill](https://www.waybill.to/) | Compares landed cost and deadlines and maintains a fallback supplier. |
| [Zip](https://lp.ziphq.com/rs/195-QFD-187/images/eBook___Zip_spend_control_made_easy.pdf?version=0#page=6) | Coordinates purchasing workflows. Approval orchestration is established territory. |
| [Coupa](https://docs.coupa.com/en/supplier-documentation/coupa-for-suppliers/the-coupa-supplier-portal-or-csp/features-and-processes-in-the-coupa-supplier-portal/sourcing/sourcing-event-status-for-suppliers) | Tracks supplier sourcing event states through award. This source establishes workflow only. |
| [SAP Ariba](https://help.sap.com/docs/strategic-sourcing/event-management/bid-comparison-ui) | Offers a dedicated sourcing bid comparison interface. |
| [Ivalua](https://www.ivalua.com/wp-content/uploads/2020/05/datasheet-Direct-Materials-Sourcing_Procurement.pdf#page=2) | Scores and compares bids, including split awards. DecisionProof’s single-winner demo has a narrower scope. |
| [JAGGAER](https://www.jaggaer.com/wp-content/uploads/2024/06/JAGGAER-Advanced-Sourcing-Services-Overview.pdf#page=5) | Offers advanced sourcing optimisation and analytics training. |
| [Keelvar](https://www.keelvar.com/sourcing-optimization-software) | Supports RFQ and RFP optimisation. Scenario comparison alone is a weak novelty claim. |
| [Fairmarkit](https://docs.fairmarkit.com/buyers/requests-intake-buyers/ai-bid-analysis-agent) | Analyses supplier responses including prices and delivery timelines after closure. |
| [TradeItBridge](https://tradeitbridge.com/ai-supplier-quote-comparison/) | Publishes an evidence-checking method for quotations. Guidance, not proof of deployed software. |
| [AXYALE](https://www.axyale.com/en/resources/ia/supplier-offer-comparison) | Explains like-for-like comparison and missing services. Treat as practice guidance. |

**Positioning.** A buyer can see exactly which missing term could reverse the ranking, test the boundary, request evidence and replay the revised recommendation. Demonstrate the whole sequence. Avoid claims of first-to-market status or universal accuracy. Obtain a redacted quote and timed comparison from a consenting buyer before claiming savings.

## Research translated to acceptance tests

- [Targeted Evidence Collection for Uncertain Supplier Selection](https://pure.manchester.ac.uk/ws/portalfiles/portal/170392323/Targeted_Evidence_Collection_for_Uncertain_Supplier_Selection_AMM_.pdf#page=2) examines uncertainty in supplier comparisons. Prioritise an unanswered question if plausible answers can reverse an award. Test with a competing bid that remains more expensive under all admissible prices. A cost crossover is a special case, not an implementation of the full research method.
- [Gao et al., ALCE](https://arxiv.org/abs/2305.14627) distinguishes citation quality from other answer properties. Score evidence completeness separately from claim support. A source span stating a unit price supports the rate but cannot establish a total without scope and quantity. Independently label the arithmetic inputs, currency, period and quantity.
- [The IETF cross-agent scheduling draft](https://www.ietf.org/ietf-ftp/internet-drafts/draft-das-agent-remediation-collision-scheduling-00.html) is a proposal, not a standard. Test concurrent approval of an obsolete recommendation when a revised quote arrives. Verify the final state and history after both operations finish.

## PDF release decision

[PyMuPDF](https://pymupdf.readthedocs.io/en/2.0/about.html) offers AGPL and commercial routes. An MIT notice on project-authored files does not grant new rights to the dependency. Before public distribution, inventory direct and transitive dependencies, shipped binaries, container layers and notices. Obtain a compatibility decision for the actual distribution. Do not automatically relicense the repository.

| Candidate | Engineering trade-off |
|---|---|
| [pypdf](https://github.com/py-pdf/pypdf/blob/main/LICENSE) | BSD-style licence. Consider for text and structure. Page rendering needs a separate solution. |
| [pdfplumber](https://github.com/jsvine/pdfplumber/blob/stable/LICENSE.txt) and [pdfminer.six](https://github.com/pdfminer/pdfminer.six/blob/master/pyproject.toml) | MIT. Useful for text positions and tables. Check rendering dependencies separately. |
| [pypdfium2](https://github.com/pypdfium2-team/pypdfium2) | Candidate for rasterisation. Review the precise PDFium build and all bundled third-party notices alongside the wrapper licence. |

Prefer a controlled trial of pdfplumber for geometry with pypdfium2 for rendering. Test hidden text, white text, cropped pages, rotation, scanned images, page mapping, highlights, malformed documents and quote extraction parity. Review direct and transitive licences at pinned versions. Never let an unreadable page establish a verified price. This assessment is not legal clearance or a completed migration.

## Independent judge review

Against the [participant guide](https://spaces.geekroom.co.in/images/programs/future-agi-hacks/participant-guide.pdf), demonstrate four separate claims.

1. Business value. Show the £18,000 apparent saving becoming a £26,000 premium on synthetic data. Disclose the absence of measured customer ROI.
2. Live execution. Let a judge choose the unresolved migration cost and show a tie at £5,000. Keep sandbox changes separate from the signed quotation.
3. Reliability. Show the first failing per-office case, original passage, corrected interpretation and the frozen first-run error counts. Hold an award if quantity cannot be established.
4. Agent design. Show which evidence the agent chose to retrieve, how a response changed its plan and when it escalated. Label deterministic operation if model access is absent.

For the bonus, show a full execution trace, scored evaluations and a traced failure followed by a retest. A local arithmetic test cannot establish hosted integration. Keep results from tuned datasets separate from evaluations on fresh bids.
