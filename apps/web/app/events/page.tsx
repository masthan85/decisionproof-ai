"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Shell, { useUser } from "@/components/Shell";
import { api, STATE_TONE, when } from "@/lib/api";

type Ev = { id: number; title: string; stage: string; is_demo: boolean; state: string | null; state_label: string | null;
  recommended: string | null; suppliers: number; documents: number; created_at: string; award: any };

const samples = [
  ["Data platform", "We need a data platform for 500 users over three years. Include implementation, data migration, reporting, hosting and support."],
  ["CRM software", "We need CRM licences for 80 users over two years. Include implementation, data migration, training and ongoing support."],
  ["Cloud hosting", "We need cloud hosting for three years. Include migration, licence fees, support and the cost of moving our data at the end of the contract."],
  ["Analytics tools", "We need reporting and analytics software for 50 users for one year. Include licences, dashboard setup, training and support."],
];

function resume(e: Ev, role?: string) {
  if (role === "auditor" || (e.award && !e.award.stale)) return ["View history", "/history"];
  if (role === "approver") return e.state ? ["Review decision", "/report"] : ["View progress", ""];
  if (e.award?.stale) return ["Check new evidence", ""];
  if (e.stage === "intake") return ["Review criteria", "/setup"];
  if (e.stage === "criteria_approved") return ["Review request", "/setup"];
  if (!e.state) return [e.documents ? "Check documents" : "Add quotes", "/documents"];
  return ["View decision", ""];
}

export default function Events() {
  const [creating,setCreating] = useState(false);
  const [loading,setLoading] = useState(true);
  const [intent,setIntent] = useState("");
  const [events, setEvents] = useState<Ev[]>([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("");
  const [title, setTitle] = useState("");
  const [confirmDelete, setConfirmDelete] = useState<number | null>(null);
  async function remove(id: number) {
    setError("");
    try { await api(`/api/events/${id}`, { method: "DELETE" }); setConfirmDelete(null); load(); } catch (e: any) { setError(e.message); }
  }
  const [req, setReq] = useState("");
  const user = useUser();
  const router = useRouter();
  const load = () => api<Ev[]>("/api/events").then(setEvents).catch((e) => setError(e.message));
  useEffect(() => {
    const update=()=>{
      const v=new URLSearchParams(location.search).get("new") || "";
      setIntent(v);setCreating(!!v);
    };
    update();window.addEventListener("popstate",update);
    load().finally(()=>setLoading(false));
    return ()=>window.removeEventListener("popstate",update);
  }, []);
  function edit(on:boolean){
    history.pushState(null,"",on?"/events?new=quotes":"/events");
    setCreating(on);setIntent(on?"quotes":"");
    window.scrollTo(0,0);
  }

  async function startDemo() {
    setBusy("demo"); setError("");
    try {
      const { event_id } = await api("/api/demo/reset", { method: "POST" });
      await api(`/api/events/${event_id}/criteria/approve`, { method: "POST" });
      await api(`/api/events/${event_id}/rfq/approve`, { method: "POST", json: {} });
      await api(`/api/demo/${event_id}/load-responses`, { method: "POST" });
      router.push(`/events/${event_id}`);
    } catch (e: any) { setError(e.message); setBusy(""); }
  }
  async function create(e: React.FormEvent) {
    e.preventDefault(); setBusy("new"); setError("");
    try {
      const r = await api("/api/events", { method: "POST", json: { title, requirement: req } });
      router.replace(`/events/${r.id}/setup`);
    } catch (e: any) { setError(e.message); setBusy(""); }
  }
  const [query, setQuery] = useState("");
  const stages: Record<string,string> = {intake:"Draft",criteria_approved:"Criteria approved",collecting:"Collecting quotes",analysed:"Analysed",rejected:"Rejected"};
  const [filter,setFilter]=useState("All");
  const group=(e:Ev)=>e.award?.stale?"Recheck":e.award?"Closed":"In progress";
  const visible = events.filter(e => (filter==="All" || group(e)===filter) && e.title.toLowerCase().includes(query.trim().toLowerCase()));
  const buyer = user?.role === "buyer";
  return (
    <Shell>
      <div className="stack">
        <div className="row between">
          <div><p className="dp-label">{user?.name} · {user?.title}</p>
            <h1 className="t-h1">{buyer ? creating ? intent==="plan"?"Prepare a request":"New purchase" : "Purchases" : user?.role === "auditor" ? "Review purchase history" : "Review purchases"}</h1>
          </div>
          {buyer && <button className={creating?"btn":"btn primary"} disabled={!!busy} onClick={()=>edit(!creating)}>{creating?"← Back to purchases":"+ Create new"}</button>}
        </div>
        {buyer && !creating && !loading && !events.length && !error && <section className="sheet pad stack">
          <h2 className="t-h2">No purchases yet.</h2>
          <p className="measure t-muted">Choose Create new to describe your requirements. You can review the request before uploading quotes.</p>
          <Link href="/#guide">Help me choose a starting point →</Link>
        </section>}
        {error && <p role="alert" className="notice hold">{error}</p>}
        {buyer && <>
          {creating && <form className="sheet pad stack" onSubmit={create}>
            <p className="dp-label">Purchase brief</p>
            <p className="t-muted">Start with your own words or use one of the examples. Next, you’ll check the criteria.</p>
            <label className="field"><span>Describe your purchase</span>
              <textarea className="input" rows={3} value={req} onChange={e => setReq(e.target.value)} required minLength={20} maxLength={8000}
                placeholder="For example, we need cloud hosting for three offices over two years, including migration and support." /></label>
            <div className="row">
              <span className="t-small t-muted">Try an editable example</span>
              {samples.map(([name, brief]) => <button type="button" className="btn dp-example" key={name}
                onClick={() => {
                  if (req.trim() && !samples.some(s => s[1] === req) && !window.confirm("Replace your description with this example?")) return;
                  setReq(brief);
                  if (!title || samples.some(s => s[0] === title)) setTitle(name);
                }}>{name}</button>)}
            </div>
            <label className="field"><span>Purchase name</span>
              <input className="input" placeholder="A short name to find this later" value={title} onChange={e => setTitle(e.target.value)} required minLength={3} maxLength={200} /></label>
            <div className="dp-start">
              <button className="btn primary" disabled={!!busy}>{busy === "new" ? "Preparing…" : "Create purchase and review criteria"}</button>
              <span className="t-small t-muted">You can add quotes after reviewing the request. Nothing is sent to suppliers.</span>
            </div>
          </form>}
          {!creating && !user?.local && <section className="dp-demo">
            <div><h2 className="t-h3">Want to see how it works first?</h2>
            <p className="t-small">Compare four sample bids and investigate a missing price. Starting again resets the sample case.</p></div>
            <button className="btn" onClick={startDemo} disabled={!!busy}>{busy === "demo" ? "Preparing…" : "Start the demonstration"}</button>
          </section>}
        </>}
        {loading ? <p role="status">Loading purchases…</p> : !creating && (events.length > 0 || !buyer) && <section aria-labelledby="list">
          <div className="row between">
            <h2 id="list" className="t-h2">Your purchases</h2>
            <input className="input dp-search" type="search" aria-label="Find a purchase" placeholder="Search by purchase name" value={query} onChange={e => setQuery(e.target.value)} />
          </div>
          <div className="purchase-filters" role="group" aria-label="Purchase status">
            {["All","In progress","Recheck","Closed"].map(f=>
              <button key={f} aria-pressed={filter===f} onClick={()=>{setFilter(f);setConfirmDelete(null);}}>
                {f} <span>{f==="All"?events.length:events.filter(e=>group(e)===f).length}</span>
              </button>)}
          </div>
          {!visible.length ? <p className="t-muted" role="status">{query || filter!=="All" ? "No matching purchases. Try a different name or status." : "No purchases yet."}</p> : (
            <div className="sheet scroll-x purchase-wrap" style={{ marginTop: 10 }}>
              <table className="ledger purchase-list">
                <thead><tr><th>Purchase</th><th>Next step</th><th>Status</th><th>Recommended</th><th>Documents</th><th>Created</th>{buyer && <th><span className="sr-only">Actions</span></th>}</tr></thead>
                <tbody>
                  {visible.map((e) => (
                    <tr key={e.id}>
                      <td><Link href={`/events/${e.id}`}>{e.title}</Link>{e.is_demo && <span className="t-small t-muted"> (synthetic)</span>}</td>
                      <td><Link href={`/events/${e.id}${resume(e, user?.role)[1]}`}>{resume(e, user?.role)[0]}</Link></td>
                      <td>{e.award?.stale ? <span className="stamp tone-caution">Approval stale</span> : e.award?.outcome === "rejected" ? <span className="stamp tone-hold">Rejected</span> : e.award ? <span className="stamp tone-proof">Awarded to {e.award.supplier ?? "none"}</span> : e.state ?
                        <span className={`stamp tone-${STATE_TONE[e.state] ?? "neutral"}`}>{e.state_label}</span> : <span className="t-muted">{stages[e.stage] ?? e.stage.replaceAll("_"," ")}</span>}</td>
                      <td data-label="Recommended">{e.recommended ?? "None yet"}</td>
                      <td data-label="Documents">{e.documents}</td>
                      <td data-label="Created" className="t-muted">{when(e.created_at)}</td>
                      {buyer && <td>{confirmDelete === e.id
                        ? <span className="row" style={{ justifyContent: "flex-end" }}><button className="btn danger" onClick={() => remove(e.id)}>Delete documents and analysis</button>
                            <button className="btn quiet" onClick={() => setConfirmDelete(null)}>Keep</button></span>
                        : <button className="btn quiet" onClick={() => setConfirmDelete(e.id)} aria-label={`Delete ${e.title}`}>Delete</button>}</td>}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>}
      </div>
    </Shell>
  );
}
