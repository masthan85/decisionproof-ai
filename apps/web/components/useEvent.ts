"use client";
import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";

export type Line = {
  id: number; supplier: string; category: string; label: string; basis: string; amount: string | null; currency: string;
  status: string; note: string; duplicate_of: number | null; qualifiers: string[];
  evidence: { document_id: string; document_name: string; document_version: number; locator: Record<string, any>;
    quote: string; method: string; gate: string; gate_reason: string } | null;
};
export type Component = { category: string; label: string; kind: string; status: string; term_amount: string | null; display: string;
  explanation: string; line_ids: number[] };
export type SupplierCost = { known_total: string; display: string; complete: boolean; unknowns: string[]; assumptions: string[];
  notes: string[]; headline: string | null; components: Record<string, Component> };
export type Threshold = { supplier: string; categories: string[]; labels: string[]; value: string | null; display: string | null;
  rival: string; can_change_winner: boolean; kind: string; explanation: string; rival_uncertain: boolean };
export type Decision = { state: string; state_label: string; recommended: string | null; leader: string | null;
  ranking: { supplier: string; known_total: string; display: string; complete: boolean }[]; thresholds: Threshold[];
  headline_findings: string[]; explanation: string; next_action: string; eligible: string[]; excluded: Record<string, string> };
export type Finding = { code: string; severity: string; title: string; detail: string; supplier: string | null; source: string };
export type Analysis = { version: number; trigger: string; created_at: string; changes: string[]; decision: Decision;
  suppliers: Record<string, SupplierCost>; lines: Line[]; findings: Finding[]; questions: any[]; injections: any[]; rates_version: string; base_currency?: string };
export type EventData = {
  id: number; title: string; stage: string; is_demo: boolean; requirement: string; spec: any; criteria: any; criteria_version: number;
  criteria_hash: string | null; criteria_approved_by: string | null; rfq: any; rfq_status: string | null; award: any;
  supplier_list: { name: string; organisation: string; eligibility: string }[];
  document_list: { id: number; supplier: string; name: string; version: number; status: string; error: string | null; pages: number;
    size: number; source: string; warnings: string[]; spans: number; created_at: string }[];
  analysis: Analysis | null; state: string | null; state_label: string | null; recommended: string | null;
};

export function useEvent(id: number) {
  const [data, setData] = useState<EventData | null>(null);
  const [error, setError] = useState("");
  const reload = useCallback(async () => {
    try {
      setData(await api<EventData>(`/api/events/${id}`));
      setError("");
    } catch (e: any) {
      setError(e.message);
    }
  }, [id]);
  useEffect(() => { reload(); }, [reload]);
  return { data, error, reload };
}

export const CATEGORY_ORDER = ["licence", "implementation", "support", "migration", "hosting", "training", "exit", "discount"];
