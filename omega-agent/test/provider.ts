// A stand-in for the model in tests: it follows a fixed plan, one tool call a turn. No network, no key.
import type { ModelProvider } from "@future-agi/omega-core";

export function plan(options: { killAtTurn?: number; log?: (name: string) => void } = {}): ModelProvider {
  let turn = 0;
  return {
    id: "scripted",
    supports: ["text"],
    async generate(request: any) {
      const results = request.messages.filter((m: any) => m.role === "tool");
      turn = results.length;
      if (options.killAtTurn === turn) process.kill(process.pid, "SIGKILL");
      const purchase = () => {
        for (const m of results) {
          const found = String(typeof m.content === "string" ? m.content : JSON.stringify(m.content)).match(/purchase_id\\?"?:\s*(\d+)/);
          if (found) return Number(found[1]);
        }
        throw new Error("no purchase id yet");
      };
      const steps: [string, () => Record<string, unknown>][] = [
        ["list_job_folder", () => ({})],
        ["read_note", () => ({ file: "brief.md" })],
        ["open_purchase", () => ({ title: "Case management software 2027", requirement: "Case management software for a team of 40 for three years." })],
        ["add_quotation", () => ({ purchase_id: purchase(), supplier: "Supplier A", file: "quotation.txt" })],
        ["add_quotation", () => ({ purchase_id: purchase(), supplier: "Supplier B", file: "quotation.txt" })],
        ["analyse", () => ({ purchase_id: purchase() })],
        ["check_readiness", () => ({ purchase_id: purchase() })],
      ];
      const step = steps[turn];
      if (!step) return { content: "Prepared. A person must approve the criteria and confirm requirements." };
      return { content: "", toolCalls: [{ id: `call-${turn}`, name: step[0], arguments: step[1]() }] };
    },
  } as ModelProvider;
}
