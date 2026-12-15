export const API = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export type User = { id: number; name: string; title: string; role: string; supplier: string | null };

export function session(): { token: string; user: User } | null {
  if (typeof window === "undefined") return null;
  try {
    const raw = window.sessionStorage.getItem("dp-session");
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

export function saveSession(s: { token: string; user: User } | null) {
  try {
    if (s) window.sessionStorage.setItem("dp-session", JSON.stringify(s));
    else window.sessionStorage.removeItem("dp-session");
  } catch {
    /* storage unavailable: the session lasts for this page only */
  }
}

export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message); }
}

export async function api<T = any>(path: string, opts: RequestInit & { json?: unknown } = {}): Promise<T> {
  const s = session();
  const headers: Record<string, string> = { ...(opts.headers as Record<string, string>) };
  if (s) headers.Authorization = `Bearer ${s.token}`;
  let body = opts.body;
  if (opts.json !== undefined) { headers["Content-Type"] = "application/json"; body = JSON.stringify(opts.json); }
  let res: Response;
  try {
    res = await fetch(API + path, { ...opts, headers, body });
  } catch {
    throw new ApiError(0, "The DecisionProof service is not reachable. Start the backend and try again.");
  }
  if (res.status === 401) { saveSession(null); if (typeof window !== "undefined") window.location.href = "/"; }
  const type = res.headers.get("content-type") || "";
  const data = type.includes("json") ? await res.json() : await res.text();
  if (!res.ok) throw new ApiError(res.status, (data && (data as any).detail) || `Request failed (${res.status})`);
  return data as T;
}

export async function download(path: string, filename: string) {
  const s = session();
  const res = await fetch(API + path, { headers: s ? { Authorization: `Bearer ${s.token}` } : {} });
  if (!res.ok) throw new ApiError(res.status, "Download failed");
  const url = URL.createObjectURL(await res.blob());
  const a = document.createElement("a");
  a.href = url; a.download = filename; a.click();
  URL.revokeObjectURL(url);
}

export async function imageUrl(path: string): Promise<string> {
  const s = session();
  const res = await fetch(API + path, { headers: s ? { Authorization: `Bearer ${s.token}` } : {} });
  if (!res.ok) throw new ApiError(res.status, "Page image unavailable");
  return URL.createObjectURL(await res.blob());
}

export const STATE_TONE: Record<string, "proof" | "caution" | "hold" | "neutral"> = {
  verified_recommendation: "proof", approved: "proof",
  conditional_recommendation: "caution", decision_sensitive: "caution",
  insufficient_evidence: "hold", conflicting_evidence: "hold", human_review_required: "caution",
  no_eligible_supplier: "hold", rejected: "hold",
};

export function when(iso?: string | null) {
  if (!iso) return "";
  const d = new Date(iso.endsWith("Z") || iso.includes("+") ? iso : iso + "Z");
  return d.toLocaleString("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
}

export function locator(loc: Record<string, any> | undefined) {
  if (!loc) return "";
  if (loc.page) return `page ${loc.page}`;
  if (loc.cell) return `${loc.sheet ?? "sheet"}, cell ${loc.cell}`;
  if (loc.paragraph) return `paragraph ${loc.paragraph}`;
  if (loc.table) return `table ${loc.table}, row ${loc.row}`;
  if (loc.row) return `row ${loc.row}`;
  if (loc.line) return `line ${loc.line}`;
  return Object.entries(loc).map(([k, v]) => `${k} ${v}`).join(", ");
}
