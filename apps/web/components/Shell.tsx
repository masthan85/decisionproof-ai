"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";
import Hallmark from "@decisionproof/ui/Hallmark";
import { api, saveSession, session, type User } from "@/lib/api";

export function useUser(): User | null {
  const [u, setU] = useState<User | null>(null);
  useEffect(() => setU(session()?.user ?? null), []);
  return u;
}

export default function Shell({ children, eventId, title }: { children: ReactNode; eventId?: number; title?: string }) {
  const [expanded,setExpanded]=useState(false);
  const path = usePathname();
  const router = useRouter();
  const user = useUser();
  useEffect(() => {
    if (!session()) router.replace("/");
  }, [router]);
  const link = (href: string, label: string) => (
    <Link href={href} aria-current={path === href ? "page" : undefined}>{label}</Link>
  );
  const supplier = user?.role === "supplier";
  return (
    <div className="shell">
      <a className="skip" href="#content">Skip to content</a>
      <div className="compact-bar"><Link href="/#start-here">DecisionProof</Link><button className="btn" aria-controls="main-navigation" aria-expanded={expanded} onClick={()=>setExpanded(!expanded)}>{expanded?"Close menu":"Menu"}</button></div>
      <nav id="main-navigation" className="rail" aria-label="Main" data-expanded={expanded}>
        <div className="row" style={{ padding: "0 10px 14px", gap: 10 }}>
          <Hallmark />
          <div>
            <div className="t-h3">DecisionProof</div>
            <div className="t-small t-muted brand-sub">Every recommendation must survive a challenge</div>
          </div>
        </div>
        {supplier ? (
          <>{link("/inbox", "Clarification inbox")}</>
        ) : (
          <>
            {link("/#start-here", "Start here")}
            {link("/#prices", "Compare products")}
            {link("/events", "Purchases")}
            {eventId && (
              <>
                <div className="group">{title ?? "This event"}</div>
                {link(`/events/${eventId}`, "Decision")}
                {link(`/events/${eventId}/setup`, "Requirement and criteria")}
                {link(`/events/${eventId}/documents`, "Supplier documents")}
                {link(`/events/${eventId}/scenarios`, "Scenarios")}
                {link(`/events/${eventId}/challenge`, "Challenge and risks")}
                {link(`/events/${eventId}/clarifications`, "Clarifications")}
                {link(`/events/${eventId}/report`, "Report and approval")}
                {link(`/events/${eventId}/history`, "History and audit")}
                {link(`/events/${eventId}/traces`, "Agent trace")}
              </>
            )}
            <div className="group">Assurance</div>
            {link("/reliability", "Reliability")}
            {link("/settings", "Settings")}
          </>
        )}
        <div className="group">Signed in</div>
        <div style={{ padding: "0 10px" }} className="t-small">
          <div>{user?.name}</div>
          <div className="t-muted">{user?.title}</div>
          <button className="btn quiet" style={{ paddingLeft: 0 }} onClick={async () => { try { await api("/api/auth/logout", {method:"POST"}); } finally { saveSession(null); router.replace("/"); } }}>
            {user?.local ? "Sign out" : "Switch person"}
          </button>
        </div>
      </nav>
      <main id="content" className="main">{children}</main>
    </div>
  );
}
