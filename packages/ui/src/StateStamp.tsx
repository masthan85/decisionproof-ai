export type Tone = "proof" | "caution" | "hold" | "neutral";

/** Colour encodes what a result may claim: proof (cited, complete), caution (assumption), hold (cannot be relied on). */
export const STATE_TONE: Record<string, Tone> = {
  verified_recommendation: "proof", approved: "proof",
  conditional_recommendation: "caution", decision_sensitive: "caution", human_review_required: "caution",
  insufficient_evidence: "hold", conflicting_evidence: "hold", no_eligible_supplier: "hold", rejected: "hold",
};

export default function StateStamp({ state, label, tone, id }: { state?: string; label: string; tone?: Tone; id?: string }) {
  const t = tone ?? (state ? STATE_TONE[state] : undefined) ?? "neutral";
  return <span id={id} className={`stamp tone-${t}`}>{label}</span>;
}
