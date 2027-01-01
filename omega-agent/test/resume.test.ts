// Stops a job part way with SIGKILL, runs it again and checks that it finished without doing anything twice.
// Needs the API's Python packages: set PYTHON to that interpreter.
import assert from "node:assert/strict";
import { spawn, spawnSync } from "node:child_process";
import { mkdtemp, readFile, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { after, before, test } from "node:test";
import { createApi } from "../src/api.ts";
import { runJob, saveJob } from "../src/run.ts";
import { jobTools } from "../src/tools.ts";

const root = resolve(import.meta.dirname, "..", "..");
const folder = join(root, "omega-agent", "jobs", "office-software");
const url = "http://127.0.0.1:8765";
let server: ReturnType<typeof spawn>, work: string;

before(async () => {
  work = await mkdtemp(join(tmpdir(), "dp-omega-"));
  const path = ["packages/evidence-engine", "packages/financial-engine", "packages/decision-engine", "agents/requirements",
    "agents/extraction", "agents/verification", "agents/challenger", "agents/clarification", "apps/api"].map((p) => join(root, p)).join(":");
  server = spawn(process.env.PYTHON ?? "python", ["-m", "uvicorn", "app.api:app", "--port", "8765"], {
    env: { ...process.env, PYTHONPATH: path, DATABASE_URL: `sqlite:///${join(work, "dp.db")}`, UPLOAD_DIR: join(work, "uploads"),
           LLM_PROVIDER: "none", DP_AGENT: "0" },
    stdio: "ignore",
  });
  for (let i = 0; i < 100; i++) {
    try { if ((await fetch(`${url}/api/health`)).ok) return; } catch {}
    await new Promise((r) => setTimeout(r, 200));
  }
  throw new Error("The API did not start");
});

after(async () => { server.kill(); await rm(work, { recursive: true, force: true }); });

const run = (state: string, id: string, killAt?: number, trace?: string) =>
  spawnSync(process.execPath, [join(import.meta.dirname, "child.ts"), state, id, url, ...(killAt ? [String(killAt)] : [])],
            { encoding: "utf8", timeout: 60_000, env: { ...process.env, ...(trace ? { OMEGA_TRACE_FILE: trace } : {}) } });

test("a job killed half way carries on and does nothing twice", async () => {
  const state = join(work, "state");
  await saveJob(state, { id: "job1", task: "Compare the quotations.", folder });

  const stopped = run(state, "job1", 4);  // killed after the first quotation has gone in
  assert.equal(stopped.signal, "SIGKILL", stopped.stderr);

  const trace = join(work, "resume-trace.json");
  const resumed = run(state, "job1", undefined, trace);
  assert.equal(resumed.status, 0, resumed.stderr);
  const out = JSON.parse(resumed.stdout.trim().split("\n").at(-1)!);

  const api = createApi(url, {});
  const purchases = (await api.call("GET", "/api/events")).filter((e: any) => !e.is_demo);
  assert.equal(purchases.length, 1);
  const purchase = await api.call("GET", `/api/events/${purchases[0].id}`);
  assert.deepEqual(purchase.supplier_list.map((s: any) => s.name), ["Supplier A", "Supplier B"]);
  assert.equal(purchase.document_list.length, 2);
  assert.equal(out.purchaseId, purchases[0].id);
  assert.equal(out.status.ready, false);  // nobody has approved the criteria, and the agent cannot
  // Finished steps came back from the journal, not from doing them again.
  const replayed = (await readFile(trace, "utf8")).match(/"tool\.replayed"/g) ?? [];
  assert.ok(replayed.length >= 3, `only ${replayed.length} steps were replayed`);
});

test("the agent has no way to approve or award, and cannot read outside the job folder", async () => {
  const tools = jobTools(createApi(url, {}), folder, () => {});
  assert.deepEqual(tools.map((t) => t.name).filter((n) => /approve|award|send|eligib/i.test(n)), []);
  const note = tools.find((t) => t.name === "read_note")!;
  await assert.rejects(async () => (note.execute as any)({ file: "../../package.json" }, {}), /outside the job folder/);
});

test("a real Claude run is offered only the job's own tools, with no web access", async () => {
  const real = globalThis.fetch;
  let offered: string[] = [];
  process.env.ANTHROPIC_API_KEY ??= "test-not-a-key";
  globalThis.fetch = (async (input: any, init: any) => {
    const target = String(input?.url ?? input);
    if (!target.includes("anthropic.com")) return real(input, init);
    offered = JSON.parse(init.body).tools.map((t: any) => t.name ?? t.type);
    return new Response("{}", { status: 400 });  // nothing leaves the machine
  }) as typeof fetch;
  try {
    await assert.rejects(runJob({ id: "job2", task: "List the folder.", folder }, { state: join(work, "state2"), apiUrl: url, log: () => {} }));
  } finally {
    globalThis.fetch = real;
  }
  assert.ok(offered.includes("analyse"));
  assert.deepEqual(offered.filter((n) => /web|search|fetch|code|bash|computer/i.test(n)), []);
});
