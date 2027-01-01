"use client";
import { useEffect, useState } from "react";
import Shell from "@/components/Shell";
import { api, session } from "@/lib/api";

/** Local accounts only: the shared demonstration already has its people. */
function Team() {
  const [people, setPeople] = useState<any[] | null>(null);
  const [role, setRole] = useState("approver");
  const [msg, setMsg] = useState("");
  const load = () => api("/api/team").then(setPeople).catch((e) => setMsg(e.message));
  useEffect(() => { const u = session()?.user; if (u?.local && u.role === "buyer") load(); }, []);
  if (!people) return null;
  async function add(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault(); const form = e.currentTarget; setMsg("");
    try { await api("/api/team", { method: "POST", json: Object.fromEntries(new FormData(form)) }); form.reset(); setRole("approver"); setMsg("Added. They sign in with that username and password."); load(); } catch (x: any) { setMsg(x.message); }
  }
  return (
    <section className="sheet pad stack" aria-labelledby="team">
      <h2 id="team" className="t-h2">People in your workspace</h2>
      <ul className="list-plain">{people.map((p) => <li key={p.username}>{p.name} ({p.username}): {p.role}{p.supplier ? ` for ${p.supplier}` : ""}</li>)}</ul>
      <form className="grid-2" onSubmit={add}>
        <label className="field"><span>Display name</span><input className="input" name="name" required maxLength={80} /></label>
        <label className="field"><span>Role</span><select className="input" name="role" value={role} onChange={(e) => setRole(e.target.value)}>
          <option value="approver">Approver</option><option value="buyer">Buyer</option><option value="auditor">Auditor</option><option value="supplier">Supplier</option></select></label>
        <label className="field"><span>Username</span><input className="input" name="username" required pattern="[a-zA-Z0-9_.\-]{3,48}" autoComplete="off" /></label>
        <label className="field"><span>Password, at least 12 characters</span><input className="input" name="password" type="password" required minLength={12} autoComplete="new-password" /></label>
        {role === "supplier" && <label className="field"><span>Supplier name, as on the purchase</span><input className="input" name="supplier" required maxLength={120} /></label>}
        <div className="row"><button className="btn primary">Add person</button></div>
      </form>
      {msg && <p role="status" className="notice">{msg}</p>}
    </section>
  );
}

export default function Settings() {
  const [s, setS] = useState<any>(null);
  const [err, setErr] = useState("");
  const [theme, setTheme] = useState("system");
  useEffect(() => {
    api("/api/settings/status").then(setS).catch((e) => setErr(e.message));
    try { setTheme(localStorage.getItem("dp-theme") ?? "system"); } catch {}
  }, []);
  function pick(t: string) {
    setTheme(t);
    try { localStorage.setItem("dp-theme", t); } catch {}
    if (t === "system") document.documentElement.removeAttribute("data-theme"); else document.documentElement.dataset.theme = t;
  }
  const rows: [string, string, string][] = s ? [
    ["Future AGI tracing", s.future_agi_tracing.future_agi === "configured" ? "Connected" : s.future_agi_tracing.future_agi === "error" ? "Error" : "Not connected", s.future_agi_tracing.detail],
    ["Future AGI evaluations", s.future_agi_evals.cloud ? "Cloud and local" : "Local engine only", "Cloud evaluations need FI_API_KEY."],
    ["Language model", s.language_model.available ? `On (${s.language_model.provider})` : "Off", s.language_model.detail],
    ["Database", s.database, ""],
    ["Exchange rates", s.rates.version, s.rates.label + ": " + Object.entries(s.rates.to_gbp).map(([k, v]) => `1 ${k} = £${v}`).join(", ")],
    ["Upload limit", `${s.upload_limit_mb} MB`, ""],
    ["Mask supplier values in traces", s.trace_masking, "Set MASK_TRACE_VALUES=true to hash values before export."],
    ["Messages to suppliers", "Sandbox", s.external_messages],
  ] : [];
  return (
    <Shell>
      <div className="stack">
        <h1 className="t-h1">Settings and integrations</h1>
        {err && <p role="alert" className="notice hold">{err}</p>}
        <div className="sheet scroll-x"><table className="ledger"><tbody>{rows.map(([a, b, c]) => (
          <tr key={a}><td>{a}</td><td style={{ textAlign: "left" }}><strong>{b}</strong>{c && <div className="t-small t-muted">{c}</div>}</td></tr>))}</tbody></table></div>
        <Team />
        <fieldset className="sheet pad"><legend className="t-h3">Appearance</legend>
          <div className="row" style={{ marginTop: 8 }}>{["system", "light", "dark"].map((t) => (
            <label key={t} className="row" style={{ gap: 6 }}><input type="radio" name="theme" checked={theme === t} onChange={() => pick(t)} />{t[0].toUpperCase() + t.slice(1)}</label>))}</div>
        </fieldset>
      </div>
    </Shell>
  );
}
