"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";
import { saveSession, session, type User } from "@/lib/api";

function Mark() {
  // An assay hallmark: a shield-like frame holding a tick. Original drawing.
  return (
    <svg width="26" height="26" viewBox="0 0 26 26" aria-hidden="true">
      <path d="M13 2 L23 6 V13 C23 19 18.5 23 13 24.5 C7.5 23 3 19 3 13 V6 Z" fill="none" stroke="currentColor" strokeWidth="2" />
      <path d="M8.5 13.2 L11.8 16.4 L17.8 9.6" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

export function useUser(): User | null {
  const [u, setU] = useState<User | null>(null);
  useEffect(() => setU(session()?.user ?? null), []);
  return u;
}

export default function Shell({ children, eventId, title }: { children: ReactNode; eventId?: number; title?: string }) {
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
      <nav className="rail" aria-label="Main">
        <div className="row" style={{ padding: "0 10px 14px", gap: 10 }}>
          <Mark />
          <div>
            <div className="t-h3">DecisionProof</div>
            <div className="t-small t-muted brand-sub">Procurement decisions you can defend</div>
          </div>
        </div>
        {supplier ? (
          <>{link("/inbox", "Clarification inbox")}</>
        ) : (
          <>
            {link("/events", "Sourcing events")}
            {eventId && (
              <>
                <div className="group">{title ?? "This event"}</div>
                {link(`/events/${eventId}`, "Decision")}
                {link(`/events/${eventId}/setup`, "Requirement and criteria")}
                {link(`/events/${eventId}/documents`, "Supplier documents")}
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
          <button className="btn quiet" style={{ paddingLeft: 0 }} onClick={() => { saveSession(null); router.replace("/"); }}>
            Switch person
          </button>
        </div>
      </nav>
      <main id="content" className="main">{children}</main>
    </div>
  );
}
