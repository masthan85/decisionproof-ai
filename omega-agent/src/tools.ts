// The agent's tools. Each one is safe to run twice, so a job that is stopped can be run again:
// purchases are found by title, suppliers by name and documents by their content.
import { readFile, readdir, realpath, stat } from "node:fs/promises";
import { join, sep } from "node:path";
import { tool } from "@future-agi/omega-core";
import type { Api } from "./api.ts";

export async function listJob(folder: string): Promise<{ suppliers: { supplier: string; files: string[] }[]; notes: string[] }> {
  const entries = await readdir(folder, { withFileTypes: true });
  const suppliers = [];
  for (const entry of entries.filter((e) => e.isDirectory() && !e.name.startsWith("."))) {
    const files = await readdir(join(folder, entry.name), { withFileTypes: true });
    suppliers.push({ supplier: entry.name, files: files.filter((f) => f.isFile()).map((f) => f.name).sort() });
  }
  return { suppliers: suppliers.sort((a, b) => a.supplier.localeCompare(b.supplier)), notes: entries.filter((e) => e.isFile()).map((e) => e.name) };
}

// Only files inside the job folder can be read, whatever path the model asks for.
async function inside(folder: string, ...parts: string[]): Promise<string> {
  const root = await realpath(folder);
  const path = await realpath(join(root, ...parts));
  if (!path.startsWith(root + sep)) throw new Error("That file is outside the job folder.");
  if ((await stat(path)).size > 10 * 1024 * 1024) throw new Error("The file is larger than 10 MB.");
  return path;
}

export function jobTools(api: Api, folder: string, done: (purchaseId: number) => void) {
  const id = { purchase_id: "integer" } as const;
  const event = (p: number) => api.call("GET", `/api/events/${p}`);
  return [
    tool({
      name: "list_job_folder", description: "List the suppliers, their quotation files and any notes in the job folder.",
      inputSchema: {}, annotations: { readOnly: true }, execute: () => listJob(folder),
    }),
    tool({
      name: "read_note", description: "Read a note at the top of the job folder, such as the buyer's instructions.",
      inputSchema: { file: "string" }, annotations: { readOnly: true },
      execute: async ({ file }: { file: string }) => ({ text: (await readFile(await inside(folder, file), "utf8")).slice(0, 8000) }),
    }),
    tool({
      name: "open_purchase", description: "Find the purchase with this title, or create it. The requirement needs at least 20 characters.",
      inputSchema: { title: "string", requirement: "string" }, annotations: { idempotent: true },
      execute: async ({ title, requirement }: { title: string; requirement: string }) => {
        const found = (await api.call("GET", "/api/events")).find((e: any) => e.title === title && !e.is_demo);
        const purchase_id: number = found ? found.id : (await api.call("POST", "/api/events", { title, requirement })).id;
        done(purchase_id);
        return { purchase_id, already_existed: Boolean(found) };
      },
    }),
    tool({
      name: "add_quotation", description: "Add one supplier's file from the job folder to the purchase.",
      inputSchema: { ...id, supplier: "string", file: "string" }, annotations: { idempotent: true },
      execute: async ({ purchase_id, supplier, file }: { purchase_id: number; supplier: string; file: string }) => {
        const path = await inside(folder, supplier, file);
        await api.call("POST", `/api/events/${purchase_id}/suppliers`, { name: supplier });
        const form = new FormData();
        form.set("supplier", supplier);
        form.set("file", new Blob([await readFile(path)]), file);
        const out = await api.call("POST", `/api/events/${purchase_id}/documents`, form);
        return { status: out.status, error: out.error ?? null };
      },
    }),
    tool({
      name: "analyse", description: "Compare the quotations. Returns the decision, totals and unknown costs worked out by the application.",
      inputSchema: id, annotations: { idempotent: true },
      execute: async ({ purchase_id }: { purchase_id: number }) => {
        await api.call("POST", `/api/events/${purchase_id}/analyse`);
        const { analysis } = await event(purchase_id);
        return {
          state: analysis.decision.state_label, recommended: analysis.decision.recommended,
          explanation: analysis.decision.explanation, next_action: analysis.decision.next_action,
          suppliers: Object.entries(analysis.suppliers).map(([name, s]: [string, any]) => ({ name, total: s.display, unknown_costs: s.unknowns })),
        };
      },
    }),
    tool({
      name: "draft_questions", description: "List the clarification questions drafted for suppliers. A person decides whether to send them.",
      inputSchema: id, annotations: { readOnly: true },
      execute: async ({ purchase_id }: { purchase_id: number }) =>
        (await api.call("GET", `/api/events/${purchase_id}/clarifications`)).map((c: any) => ({ supplier: c.supplier, question: c.question, status: c.status })),
    }),
    tool({
      name: "read_contract_terms", description: "Have the contract terms agent quote renewal, notice, liability and fee clauses.",
      inputSchema: id, annotations: { idempotent: true },
      execute: async ({ purchase_id }: { purchase_id: number }) => {
        const view = await api.call("GET", `/api/events/${purchase_id}/terms`);
        if (!view.available) return { available: false, reason: "No model is configured on the application server.", suppliers: [] };
        const read = view.review && !view.stale ? view : await api.call("POST", `/api/events/${purchase_id}/terms`);
        return { available: true, reason: "", suppliers: read.review.suppliers };
      },
    }),
    tool({
      name: "check_readiness", description: "List what is still outstanding before a person could approve.",
      inputSchema: id, annotations: { readOnly: true },
      execute: async ({ purchase_id }: { purchase_id: number }) => {
        const pack = await api.call("GET", `/api/events/${purchase_id}/assurance`);
        return { ready: pack.ready, outstanding: pack.checks.filter((c: any) => c.status !== "pass").map((c: any) => ({ check: c.label, detail: c.detail })) };
      },
    }),
  ];
}
