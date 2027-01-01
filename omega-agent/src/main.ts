// node src/main.ts --folder jobs/office-software "Compare these quotations and get them ready for approval"
// node src/main.ts --resume <job id>
import { randomUUID } from "node:crypto";
import { resolve } from "node:path";
import { parseArgs } from "node:util";
import { loadJob, runJob, type Job } from "./run.ts";

const { values, positionals } = parseArgs({
  options: { folder: { type: "string" }, resume: { type: "string" } }, allowPositionals: true,
});
const state = resolve(process.env.DP_AGENT_STATE ?? ".omega-run");
let job: Job;
if (values.resume) {
  job = await loadJob(state, values.resume);
} else if (values.folder && positionals.length) {
  job = { id: randomUUID().slice(0, 8), task: positionals.join(" "), folder: resolve(values.folder) };
} else {
  console.error('Usage: node src/main.ts --folder <job folder> "<what to do>"\n   or: node src/main.ts --resume <job id>');
  process.exit(2);
}
console.log(`Job ${job.id}. If it stops, carry on with: node src/main.ts --resume ${job.id}`);
const out = await runJob(job, {
  state, apiUrl: process.env.DP_API_URL ?? "http://127.0.0.1:8000", model: process.env.DP_AGENT_MODEL,
});
console.log(`\nAgent's summary:\n${out.summary}`);
console.log(`\nStatus from the application: ${out.status.ready ? "ready for an approver" : "not ready for approval"}`);
for (const check of out.status.checks.filter((c: any) => c.status !== "pass")) console.log(`- ${check.label}: ${check.detail}`);
