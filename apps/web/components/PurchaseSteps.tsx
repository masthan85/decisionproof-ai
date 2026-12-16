import Link from "next/link";
import type { EventData } from "./useEvent";

export default function PurchaseSteps({ data, page }: { data: EventData; page: "setup" | "documents" | "decision" }) {
  const event = "/events/" + data.id;
  const approved = data.criteria_approved_by && data.rfq_status === "approved";
  const decision = data.analysis?.decision;
  const complete = data.award && !data.award.stale;
  const action = complete ? ["See the recorded outcome and supporting evidence.", "/history", "View audit trail"]
    : !data.criteria_approved_by ? ["Check the costs, contract length and selection rules. Approve the criteria to draft your request.", "/setup#crit", "Check criteria"]
    : !approved ? ["Read the draft request and approve it before adding supplier quotes.", "/setup#rfq", "Review request"]
    : page === "documents" ? [!data.supplier_list.length ? "Add a supplier first. Then choose a file for that supplier." :
      !data.document_list.length ? "Choose a supplier and upload their quote. Repeat for each bid." :
      "Add any remaining quotes, then run the analysis. Run it again whenever evidence changes.", "", ""]
    : !decision ? ["Add each supplier and upload their quote before comparing bids.", "/documents", "Add supplier quotes"]
    : data.analysis?.questions.some(q => q.ask) ? ["Check which missing costs could change the decision and review the supplier questions.", "/clarifications", "Review questions"]
    : decision.state === "verified_recommendation" ? ["Review the evidence and prepare the recommendation for the approver.", "/report", "Open report"]
    : [decision.next_action || "Review unresolved risks before deciding.", "/challenge", "Inspect risks"];
  const steps = [["Review criteria", "/setup"], ["Add quotes", "/documents"], ["Compare bids", ""], ["Review award", "/report"]];
  return <section className="sheet dp-steps" aria-label="Purchase guide">
    <nav aria-label="Purchase stages">{steps.map(([name, path], i) =>
      <Link key={name} href={event + path} aria-current={i === ["setup","documents","decision"].indexOf(page) ? "step" : undefined}>{i+1}. {name}</Link>)}</nav>
    <div className="dp-start"><p className="t-small"><strong>Next step. </strong>{action[0]}</p>
      {action[2] && <Link className="btn" href={event + action[1]}>{action[2]}</Link>}</div>
  </section>;
}
