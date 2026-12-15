"use client";
import { useEffect, useState } from "react";
import Shell, { useUser } from "@/components/Shell";
import { api, when } from "@/lib/api";

export default function Inbox() {
  const user = useUser();
  const [items, setItems] = useState<any[]>([]);
  const [reply, setReply] = useState<Record<number, string>>({});
  const [msg, setMsg] = useState(""); const [err, setErr] = useState("");
  const load = () => api("/api/supplier/inbox").then(setItems).catch((e) => setErr(e.message));
  useEffect(() => { load(); }, []);
  async function send(id: number) {
    setErr(""); setMsg("");
    try { await api(`/api/supplier/clarifications/${id}/reply`, { method: "POST", json: { text: reply[id] } }); setMsg("Reply sent to the buyer."); await load(); }
    catch (e: any) { setErr(e.message); }
  }
  return (
    <Shell>
      <div className="stack">
        <h1 className="t-h1">Clarification inbox{user?.supplier ? `: ${user.supplier}` : ""}</h1>
        <p className="notice t-small measure">Sandbox supplier portal for the demonstration. You see only questions addressed to you, never the buyer&rsquo;s analysis or other suppliers&rsquo; prices.</p>
        {err && <p role="alert" className="notice hold">{err}</p>}
        {msg && <p role="status" className="notice">{msg}</p>}
        {items.length === 0 && <p className="t-muted">No questions for you at the moment.</p>}
        {items.map((c) => (
          <section key={c.id} className="sheet pad stack" aria-label="Question from the buyer">
            <p className="t-small t-muted">Received {when(c.sent_at)}</p>
            <blockquote className="quote">{c.question}</blockquote>
            {c.status === "answered" ? <p><strong>Your reply:</strong> {c.response}</p> : (
              <>
                <label className="field"><span>Your reply</span>
                  <textarea className="input" rows={3} maxLength={5000} value={reply[c.id] ?? ""} onChange={(e) => setReply({ ...reply, [c.id]: e.target.value })}
                    placeholder="For example: Our fixed price for data migration is £7,500." /></label>
                <div><button className="btn primary" disabled={!reply[c.id]?.trim()} onClick={() => send(c.id)}>Send reply</button></div>
              </>
            )}
          </section>
        ))}
      </div>
    </Shell>
  );
}
