"use client";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { api, saveSession, type User } from "@/lib/api";

const ROLE_TEXT: Record<string, string> = {
  buyer: "Runs the sourcing event, approves criteria and questions",
  approver: "Approves or overrides the award",
  auditor: "Reads everything, changes nothing",
  supplier: "Sees only questions addressed to them",
};

export default function SignIn() {
  const [users, setUsers] = useState<User[]>([]);
  const [error, setError] = useState("");
  const router = useRouter();
  useEffect(() => {
    api<User[]>("/api/auth/users").then(setUsers).catch((e) => setError(e.message));
  }, []);
  async function pick(u: User) {
    try {
      const r = await api<{ token: string; user: User }>("/api/auth/login", { method: "POST", json: { user_id: u.id } });
      saveSession(r);
      router.push(u.role === "supplier" ? "/inbox" : "/events");
    } catch (e: any) {
      setError(e.message);
    }
  }
  const staff = users.filter((u) => u.role !== "supplier");
  const suppliers = users.filter((u) => u.role === "supplier");
  return (
    <main id="content" className="main" style={{ margin: "0 auto", maxWidth: 880 }}>
      <div className="stack">
        <h1 className="t-display measure" style={{ marginTop: 32 }}>Which supplier is cheapest, and can you prove it?</h1>
        <p className="measure t-muted" style={{ fontSize: "1.1rem" }}>
          DecisionProof reads supplier quotes, cites every figure it uses, keeps unknown costs unknown, and tells you what would
          have to be true for its recommendation to be wrong. Every recommendation must survive a challenge.
        </p>
        <p className="notice t-small measure">
          This is a demonstration workspace. Harrowden Retail Group and all four suppliers are fictional, and every document is
          synthetic. Sign-in is simplified: choose a person to act as.
        </p>
        {error && <p role="alert" className="notice hold">{error}</p>}
        <section aria-labelledby="staff">
          <h2 id="staff" className="t-h2">Harrowden Retail Group</h2>
          <ul className="list-plain sheet pad" style={{ marginTop: 10 }}>
            {staff.map((u) => (
              <li key={u.id} className="row between">
                <div>
                  <div className="t-h3">{u.name}, {u.title}</div>
                  <div className="t-small t-muted">{ROLE_TEXT[u.role]}</div>
                </div>
                <button className="btn" onClick={() => pick(u)}>Continue as {u.name.split(" ")[0]}</button>
              </li>
            ))}
          </ul>
        </section>
        <section aria-labelledby="sup">
          <h2 id="sup" className="t-h2">Supplier portal (sandbox)</h2>
          <ul className="list-plain sheet pad" style={{ marginTop: 10 }}>
            {suppliers.map((u) => (
              <li key={u.id} className="row between">
                <div>
                  <div className="t-h3">{u.title}</div>
                  <div className="t-small t-muted">{ROLE_TEXT.supplier}</div>
                </div>
                <button className="btn" onClick={() => pick(u)}>Open inbox as {u.supplier}</button>
              </li>
            ))}
          </ul>
        </section>
      </div>
    </main>
  );
}
