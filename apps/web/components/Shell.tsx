"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { Fragment, useEffect, useState, type ReactNode } from "react";
import Hallmark from "@decisionproof/ui/Hallmark";
import { api, saveSession, session, type User } from "@/lib/api";

export function useUser(): User | null {
  const [u, setU] = useState<User | null>(null);
  useEffect(() => setU(session()?.user ?? null), []);
  return u;
}

/** A purchase is five steps; the other screens sit under the step they belong to. */
const STEPS = [
  { label: "Request", icon: "Requirement and criteria", page: "/setup", more: [["Supplier documents", "/documents"]] },
  { label: "Agent run", icon: "Agent trace", page: "/traces", more: [] },
  { label: "Decision", icon: "Decision", page: "", more: [["Scenarios", "/scenarios"], ["Challenge and risks", "/challenge"]] },
  { label: "Clarify and approve", icon: "Clarifications", page: "/clarifications", more: [["Report and approval", "/report"], ["History and audit", "/history"]] },
];

const marks: Record<string,string> = {
  "Start here":"M3 10L12 3L21 10V21H15V14H9V21H3Z",
  "Compare products":"M3 4H12L21 13L13 21L3 11ZM8 8h.1",
  "Purchases":"M3 7H21V21H3ZM8 7V3H16V7M3 12H21M11 12V14H13V12",
  "Decision":"M4 4H10V10H4ZM14 4H20V10H14ZM4 14H10V20H4ZM14 17L16 19L21 13",
  "Requirement and criteria":"M4 6L6 8L10 4M13 6H21M4 15L6 17L10 13M13 15H21",
  "Supplier documents":"M3 6H10L12 9H21V20H3ZM3 11H21",
  "Scenarios":"M3 7H10M14 7H21M3 17H6M10 17H21M10 5H14V9H10ZM6 15H10V19H6Z",
  "Challenge and risks":"M12 3L22 20H2ZM12 10V14M12 17V17.2",
  "Clarifications":"M3 4H21V17H10L5 21V17H3ZM8 9H16M8 12H13",
  "Report and approval":"M5 3H15L19 7V21H5ZM9 13L11 15L16 10",
  "History and audit":"M3 5V10H8M3 10A9 9 0 1 1 5 18M12 7V12L16 14",
  "Agent trace":"M2 12H7L10 4L14 20L17 12H22",
  "Reliability":"M4 20V12M10 20V4M16 20V9M22 20H2",
  "Settings":"M3 7H21M3 17H21M8 4V10M16 14V20"
};

export default function Shell({ children, eventId, title }: { children: ReactNode; eventId?: number; title?: string }) {
  const [expanded,setExpanded]=useState(false);
  const path = usePathname();
  const router = useRouter();
  const user = useUser();
  useEffect(() => {
    if (!session()) router.replace("/");
  }, [router]);
  const link = (href: string, label: string, icon = label, sub = false) => (
    <Link href={href} className={sub ? "sub" : undefined} aria-current={path === href ? "page" : undefined} onClick={()=>setExpanded(false)}>
      {!sub && <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={marks[icon] || marks.Clarifications}/></svg>}
      {label}</Link>
  );
  const supplier = user?.role === "supplier";
  return (
    <div className="shell">
      <a className="skip" href="#content">Skip to content</a>
      <div className="compact-bar"><Link href="/#start-here">DecisionProof</Link><button className="btn" aria-controls="main-navigation" aria-expanded={expanded} onClick={()=>setExpanded(!expanded)}>{expanded?"Close menu":"Menu"}</button></div>
      <nav id="main-navigation" className="rail" aria-label="Main" data-expanded={expanded}>
        <div className="work-brand"><Hallmark/> DecisionProof</div>
        {supplier ? (
          <>{link("/inbox", "Clarification inbox")}</>
        ) : (
          <>
            {link("/#start-here", "Start here")}
            {link("/#prices", "Compare products")}
            {link("/events", "Purchases")}
            {eventId && (
              <>
                <div className="group">Purchase review</div>
                {STEPS.map((step) => {
                  const base = `/events/${eventId}`;
                  const open = path === base + step.page || step.more.some(([, page]) => path === base + page);
                  return (
                    <Fragment key={step.label}>
                      {link(base + step.page, step.label, step.icon)}
                      {open && step.more.map(([label, page]) => <Fragment key={label}>{link(base + page, label, label, true)}</Fragment>)}
                    </Fragment>
                  );
                })}
              </>
            )}
            {!eventId && <div className="group">Assurance</div>}
            {link("/reliability", "Reliability")}
            {link("/settings", "Settings")}
          </>
        )}
        <div className="group user-label">Signed in</div>
        <div style={{ padding: "0 10px" }} className="t-small">
          <div>{user?.name}</div>
          <div className="t-muted">{user?.title}</div>
          <button className="btn quiet" style={{ paddingLeft: 0 }} onClick={async () => { try { await api("/api/auth/logout", {method:"POST"}); } finally { saveSession(null); router.replace("/"); } }}>
            {user?.local ? "Sign out" : "Switch person"}
          </button>
        </div>
      </nav>
      <main id="content" className="main">
        {eventId && <nav className="trail" aria-label="Breadcrumb"><Link href="/events">Purchases</Link>
          <span aria-hidden="true">/</span>{path===`/events/${eventId}` ? "Decision" :
          <Link href={`/events/${eventId}`}>{title || "Decision"}</Link>}</nav>}
        {children}</main>
    </div>
  );
}
