import { useEffect, useState } from "react";
import { api, when } from "@/lib/api";

type Outcome = { winner: string | null; known_pence: number; migration_pence: number | null; state: string; ask_migration: boolean };
type Trial = { input: string; expected: Outcome; output: Outcome | null; before?: Pick<Outcome, "winner" | "known_pence">; score: number; reason: string; error: string | null; ms: number };
type Run = { available: boolean; generated_at: string; rows: Trial[]; median: number; p95: number; passed: number; crashes: number; unsafe: number };
const gbp = new Intl.NumberFormat("en-GB", { style: "currency", currency: "GBP" });
function result(o: Outcome) {
  return o.winner || (o.ask_migration ? "Ask Supplier D" : "Human review");
}

export default function CommercialReview() {
  const [run, setRun] = useState<Run>();
  const [filter, setFilter] = useState("all");
  const [error, setError] = useState(false);
  useEffect(() => { api<Run>("/api/reliability/commercial").then(setRun).catch(() => setError(true)); }, []);
  if (error) return <p role="alert">Could not load the commercial checks.</p>;
  if (!run) return <p>Loading commercial checks…</p>;
  if (!run.available) return <p className="notice">Run evaluations/commercial.py to generate the commercial report.</p>;
  const abstain = run.rows.filter(r => !r.expected.winner);
  const rows = run.rows.filter(r => filter === "all" || (filter === "failed" ? !r.score : r.input.startsWith(filter)));
  return <section aria-labelledby="commercial-title" className="sheet pad stack">
    <h2 className="t-h2" id="commercial-title">Commercial decision checks</h2>
    <p className="t-small t-muted">Local regression run · {when(run.generated_at)} · Synthetic GBP cases · No model or cloud evaluation</p>
    <p className="t-h2 figure">{run.passed} of {run.rows.length} passed</p>
    <p>{run.unsafe} incorrect verified decisions · {run.crashes} crashes · {abstain.filter(r => r.output && !r.output.winner && r.output.state === r.expected.state).length}/{abstain.length} correct abstentions</p>
    <p className="t-small t-muted">Median {run.median} ms · 95th percentile {run.p95} ms · Includes document processing. Known costs exclude unresolved migration.</p>
    {run.rows.some(r => r.before) && <details>
      <summary>Compare the original pricing failures with this run</summary>
      <p className="t-small t-muted">Original decisions come from the archived mixed-document review. The current column uses the latest local replay of each quote.</p>
      <div className="scroll-x"><table className="ledger">
        <thead><tr><th>Migration clause</th><th>Original winner and D total</th><th>Current decision</th><th>Current D total</th></tr></thead>
        <tbody>{run.rows.filter(r => r.before).map(r => <tr key={r.input}>
          <td>{r.input.split(" | ")[1]}</td><td>{r.before!.winner} · {gbp.format(r.before!.known_pence / 100)}</td>
          <td>{r.output ? result(r.output) : "Crashed"}</td>
          <td>{r.output?.migration_pence == null ? "Unresolved" : gbp.format(r.output.known_pence / 100)}</td>
        </tr>)}</tbody>
      </table></div>
    </details>}
    <label>Show cases{" "}<select className="input" value={filter} onChange={e => setFilter(e.target.value)}>
      <option value="all">All cases</option><option value="failed">Failures only</option>
      <option value="quote">Uploaded quotes</option><option value="reply">Supplier replies</option>
    </select></label>
    {rows.length === 0 ? <p>No matching cases.</p> : <div className="scroll-x">
      <table className="ledger"><thead><tr><th>Source and wording</th><th>Migration</th><th>D known costs</th><th>Expected</th><th>Observed</th><th>Result</th></tr></thead>
      <tbody>{rows.map(r => <tr key={r.input}><td>{r.input}</td>
        <td>{!r.output ? "Unavailable" : r.output.migration_pence === null ? "Unknown" : gbp.format(r.output.migration_pence / 100)}</td>
        <td>{r.output ? gbp.format(r.output.known_pence / 100) : "Unavailable"}</td>
        <td>{result(r.expected)}</td><td>{r.output ? result(r.output) : "Crashed"}</td>
        <td>{r.error || (r.score ? "Pass" : r.reason)}</td></tr>)}</tbody></table>
    </div>}
  </section>;
}
