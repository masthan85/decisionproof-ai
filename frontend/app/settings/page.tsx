"use client";
import { useEffect, useState } from "react";
import Shell from "@/components/Shell";
import { api } from "@/lib/api";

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
        <fieldset className="sheet pad"><legend className="t-h3">Appearance</legend>
          <div className="row" style={{ marginTop: 8 }}>{["system", "light", "dark"].map((t) => (
            <label key={t} className="row" style={{ gap: 6 }}><input type="radio" name="theme" checked={theme === t} onChange={() => pick(t)} />{t[0].toUpperCase() + t.slice(1)}</label>))}</div>
        </fieldset>
      </div>
    </Shell>
  );
}
