// npm run agent -- --folder jobs/office-software "Compare these quotations and get them ready for approval"
// npm run agent -- --resume <job id>
import { randomUUID } from "node:crypto";
import { resolve } from "node:path";
import { parseArgs } from "node:util";
import { loadJob, report, runJob, saveJob, type Job } from "./run.ts";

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
  console.error('Usage: npm run agent -- --folder <job folder> "<what to do>"\n   or: npm run agent -- --resume <job id>');
  process.exit(2);
}
await saveJob(state, job);
const resume = `npm run agent -- --resume ${job.id}`;
console.log(`Job ${job.id}. If it stops, carry on with: ${resume}`);
const apiUrl = process.env.DP_API_URL ?? "http://127.0.0.1:8000";
try {
  // Checked first, so that no model call is spent on an application that is not there.
  await fetch(`${apiUrl}/api/health`, { signal: AbortSignal.timeout(10_000) }).catch(() => {
    throw new Error(`DecisionProof AI is not running at ${apiUrl}. Start the API first (see SETUP.md).`);
  });
  const out = await runJob(job, { state, apiUrl, model: process.env.DP_AGENT_MODEL });
  console.log(`\n${report(out).join("\n")}`);
} catch (error: any) {
  console.error(`\nThe job stopped: ${String(error?.message ?? error).slice(0, 600)}\nCarry on with: ${resume}`);
  process.exitCode = 1;
}
