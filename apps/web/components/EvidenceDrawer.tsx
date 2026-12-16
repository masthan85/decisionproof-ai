"use client";
import { useEffect, useRef, useState } from "react";
import { api, imageUrl, locator } from "@/lib/api";
import type { Component, Line } from "./useEvent";

type Doc = { id: number; name: string; supplier: string; version: number; spans: { text: string; locator: any; method: string; hidden: boolean }[];
  is_pdf: boolean; sha256: string; source: string };

function same(a: any, b: any) { return JSON.stringify(a) === JSON.stringify(b); }

function LineEvidence({ line }: { line: Line }) {
  const ev = line.evidence!;
  const [doc, setDoc] = useState<Doc | null>(null);
  const [img, setImg] = useState<string>("");
  const [err, setErr] = useState("");
  useEffect(() => {
    let url = "";
    api<Doc>(`/api/documents/${ev.document_id}`).then(async (d) => {
      setDoc(d);
      if (d.is_pdf && ev.locator.page) {
        try { url = await imageUrl(`/api/documents/${d.id}/page/${ev.locator.page}`); setImg(url); } catch (e: any) { setErr(e.message); }
      }
    }).catch((e) => setErr(e.message));
    return () => { if (url) URL.revokeObjectURL(url); };
  }, [ev.document_id, ev.locator.page]);
  const idx = doc ? doc.spans.findIndex((s) => same(s.locator, ev.locator)) : -1;
  const near = doc && idx >= 0 ? doc.spans.slice(Math.max(0, idx - 2), idx + 3) : [];
  const box = ev.locator.bbox && ev.locator.page_size ? {
    left: (ev.locator.bbox[0] / ev.locator.page_size[0]) * 100, top: (ev.locator.bbox[1] / ev.locator.page_size[1]) * 100,
    width: ((ev.locator.bbox[2] - ev.locator.bbox[0]) / ev.locator.page_size[0]) * 100,
    height: ((ev.locator.bbox[3] - ev.locator.bbox[1]) / ev.locator.page_size[1]) * 100,
  } : null;
  return (
    <div className="stack">
      <blockquote className="quote">{ev.quote}</blockquote>
      <p className="t-small">
        {ev.document_name}, version {ev.document_version}, {locator(ev.locator)}. Read by {ev.method}.
      </p>
      <p className={`t-small ${ev.gate === "passed" ? "" : "unknown"}`}>
        Source check {ev.gate === "passed" ? "passed" : "failed"}: {ev.gate_reason}.
        {line.duplicate_of ? ` This line repeats line ${line.duplicate_of} and is counted once.` : ""}
      </p>
      {err && <p className="notice hold t-small">{err}</p>}
      {img && box && (
        <div className="page-wrap">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={img} alt={`Page ${ev.locator.page} of ${ev.document_name} with the cited line outlined`} />
          <div className="hl" style={{ left: `${box.left}%`, top: `${box.top}%`, width: `${box.width}%`, height: `${box.height}%` }} />
        </div>
      )}
      {!img && near.length > 0 && (
        <div className="sheet pad t-small" aria-label="Surrounding text in the source">
          {near.map((s, i) => (
            <div key={i} style={{ padding: "4px 0", fontWeight: same(s.locator, ev.locator) ? 640 : 400,
              background: same(s.locator, ev.locator) ? "var(--mark-wash)" : undefined }}>
              <span className="t-muted">{locator(s.locator)}: </span>{s.text}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export default function EvidenceDrawer({ supplier, comp, lines, onClose }: {
  supplier: string; comp: Component | null; lines: Line[]; onClose: () => void }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const opener = document.activeElement;
    const drawer = ref.current;
    drawer?.focus();
    const k = (e: KeyboardEvent) => {
      if (e.key === "Escape") { onClose(); return; }
      if (e.key !== "Tab" || !drawer) return;
      const targets = Array.from(drawer.querySelectorAll<HTMLElement>(
        'button:enabled, a[href], input:enabled, select:enabled, textarea:enabled, [tabindex="0"]'
      )).filter(el => el.getClientRects().length > 0);
      const index = targets.findIndex(el => el === document.activeElement);
      if (index === -1 || (e.shiftKey ? index === 0 : index === targets.length - 1)) {
        e.preventDefault();
        (targets[e.shiftKey ? targets.length - 1 : 0] ?? drawer).focus();
      }
    };
    window.addEventListener("keydown", k);
    return () => {
      window.removeEventListener("keydown", k);
      if (opener instanceof HTMLElement && opener.isConnected) opener.focus();
    };
  }, [onClose]);
  const cited = lines.filter((l) => l.evidence);
  return (
    <>
      <div className="drawer-back" onClick={onClose} />
      <div className="drawer pad stack" role="dialog" aria-modal="true" aria-labelledby="ev-title" tabIndex={-1} ref={ref}>
        <div className="row between">
          <h2 id="ev-title" className="t-h2">{supplier}: {comp?.label ?? "Evidence"}</h2>
          <button className="btn quiet" onClick={onClose}>Close</button>
        </div>
        {comp && (
          <p>
            <span className="figure">{comp.kind === "unknown" ? "Unknown" : comp.display}</span>. {comp.explanation}
          </p>
        )}
        {cited.length === 0 && (
          <p className="notice hold">No supplier document states this cost. It stays unknown and is never counted as zero.</p>
        )}
        {cited.map((l) => <LineEvidence key={l.id} line={l} />)}
      </div>
    </>
  );
}
