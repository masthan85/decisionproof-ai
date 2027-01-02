// Stops a job part way with SIGKILL, runs it again and checks that it finished without doing anything twice.
// Needs the API's Python packages: set PYTHON to that interpreter.
import assert from "node:assert/strict";
import { spawn, spawnSync } from "node:child_process";
import { createServer } from "node:http";
import { mkdtemp, readFile, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { after, before, test } from "node:test";
import { createApi } from "../src/api.ts";
import { report, runJob, saveJob } from "../src/run.ts";
import { jobTools } from "../src/tools.ts";
import { plan } from "./provider.ts";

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
  const tools = jobTools(createApi(url, {}), { id: "job0", folder }, () => {});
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

test("two jobs with the same title keep separate purchases and cannot write to each other's", async () => {
  const api = createApi(url, {});
  const request = { title: "Same title", requirement: "Case management software for a team of 40 for three years." };
  const call = (job: { id: string; task: string; folder: string }, name: string, args: object) =>
    (jobTools(api, job, () => {}).find((t) => t.name === name)!.execute as any)(args, {});
  const first = { id: "aaaa1111", task: "t", folder }, second = { id: "bbbb2222", task: "t", folder };
  const a = await call(first, "open_purchase", request);
  const b = await call(second, "open_purchase", request);
  assert.notEqual(a.purchase_id, b.purchase_id);
  // A job finds its own purchase again, even if it asks with another title.
  assert.equal((await call(first, "open_purchase", { ...request, title: "Renamed" })).purchase_id, a.purchase_id);
  const file = { supplier: "Supplier A", file: "quotation.txt" };
  await assert.rejects(call(second, "add_quotation", { purchase_id: a.purchase_id, ...file }), /not this job's purchase/);
  await assert.rejects(call(second, "analyse", { purchase_id: a.purchase_id }), /not this job's purchase/);
  await assert.rejects(call(second, "read_contract_terms", { purchase_id: a.purchase_id }), /not this job's purchase/);
  assert.equal((await api.call("GET", `/api/events/${a.purchase_id}`)).document_list.length, 0);
});

test("a quotation can only be filed under the supplier whose folder holds it", async () => {
  const api = createApi(url, {});
  const job = { id: "cccc3333", folder };
  const call = (name: string, args: object) => (jobTools(api, job, () => {}).find((t) => t.name === name)!.execute as any)(args, {});
  const { purchase_id } = await call("open_purchase", { title: "Filing", requirement: "Case management software for a team of 40 for three years." });
  for (const [supplier, file] of [["Supplier B", "../Supplier A/quotation.txt"], ["Supplier B/../Supplier A", "quotation.txt"], [".", "brief.md"]]) {
    await assert.rejects(call("add_quotation", { purchase_id, supplier, file }), /supplier's own folder/);
  }
  assert.equal((await api.call("GET", `/api/events/${purchase_id}`)).supplier_list.length, 0);
});

test("the same job cannot run twice at once, and a dead run does not block the next", async () => {
  const state = join(work, "state3");
  const job = { id: "dddd4444", task: "t", folder };
  await saveJob(state, job);
  await writeFile(join(state, "dddd4444.lock"), String(process.pid));  // a live process holds it
  await assert.rejects(runJob(job, { state, apiUrl: url, provider: plan(), log: () => {} }), /already running/);
  await writeFile(join(state, "dddd4444.lock"), String(spawnSync(process.execPath, ["-e", ""]).pid));
  await runJob(job, { state, apiUrl: url, provider: plan(), log: () => {} });
});

test("tool calls made at the same moment still give a job one purchase", async () => {
  const api = createApi(url, {});
  const job = { id: "eeee5555", folder };
  const open = () => (jobTools(api, job, () => {}).find((t) => t.name === "open_purchase")!.execute as any)(
    { title: "At once", requirement: "Case management software for a team of 40 for three years." }, {});
  const opened = await Promise.all([open(), open(), open(), open()]);
  assert.equal(new Set(opened.map((o: any) => o.purchase_id)).size, 1);
});

// A model that answers "busy" until the job says it is trying again.
function busy(until: () => boolean) {
  const model = plan();
  return { ...model, async generate(request: any, ...rest: any[]) {
    if (!until()) throw Object.assign(new Error("This model is currently experiencing high demand."), { status: 503 });
    return (model.generate as any)(request, ...rest);
  } } as typeof model;
}

test("a busy model is tried again and the job finishes", async () => {
  const lines: string[] = [];
  const out = await runJob({ id: "ffff6666", task: "t", folder }, { state: join(work, "state4"), apiUrl: url, retryDelays: [0, 0],
    provider: busy(() => lines.some((l) => /trying again/.test(l))), log: (l) => lines.push(l) });
  assert.ok(out.purchaseId);
});

test("a model that stays busy ends the run with its reason", async () => {
  await assert.rejects(runJob({ id: "abab7777", task: "t", folder }, { state: join(work, "state5"), apiUrl: url, retryDelays: [0],
    provider: busy(() => false), log: () => {} }), /high demand/);
});

test("the report separates what blocks approval from what was only left out", async () => {
  const out = await runJob({ id: "cdcd8888", task: "t", folder }, { state: join(work, "state6"), apiUrl: url, provider: plan(), log: () => {} });
  const text = report(out).join("\n");
  const [blocking, optional] = text.split("Not done, and not required for approval:");
  assert.match(blocking, /written by the model/);
  assert.match(blocking, /scripted/);
  assert.match(blocking, /Criteria approved/);
  assert.match(optional, /Contract terms read/);
  assert.doesNotMatch(blocking, /Contract terms read/);
});

test("contract terms that could not be read are reported as not read", async () => {
  const api = { call: async (method: string, path: string) =>
    path.endsWith("/terms") ? (method === "GET" ? { available: true, review: null } : { review: { suppliers: [{ supplier: "Supplier A", status: "incomplete" }] } })
      : { job_id: "efef9999" } };
  const tool = jobTools(api as any, { id: "efef9999", folder }, () => {}).find((t) => t.name === "read_contract_terms")!;
  const out = await (tool.execute as any)({ purchase_id: 1 }, {});
  assert.equal(out.complete, false);
  assert.deepEqual(out.not_read, ["Supplier A"]);
});

for (const [status, expected] of [[200, /Trace sent to Future AGI/], [401, /Future AGI did not receive the whole trace/],
                                   ["500, then 200", /Trace sent to Future AGI/]] as const) {
  test(`the trace is delivered before the run ends, and the result is reported (${status})`, async () => {
    const bodies: string[] = [], lines: string[] = [];
    const collector = createServer((req, res) => {
      let body = "";
      req.on("data", (d) => { body += d; });
      req.on("end", () => { bodies.push(body); res.statusCode = typeof status === "number" ? status : bodies.length === 1 ? 500 : 200; res.end("{}"); });
    });
    await new Promise<void>((done) => collector.listen(0, "127.0.0.1", done));
    Object.assign(process.env, { FI_API_KEY: "test", FI_SECRET_KEY: "test", FI_TRACES_URL: `http://127.0.0.1:${(collector.address() as any).port}/tracer/v1/traces` });
    try {
      await runJob({ id: `trace${String(status).slice(0, 3)}${expected.source.length}`, task: "t", folder }, { state: join(work, `state-trace${String(status).length}${expected.source.length}`), apiUrl: url, provider: plan(), log: (l) => lines.push(l) });
      assert.ok(bodies.some((b) => b.includes("invoke_agent")), "no trace had arrived");
      assert.match(lines.join("\n"), expected);
    } finally {
      delete process.env.FI_API_KEY; delete process.env.FI_SECRET_KEY; delete process.env.FI_TRACES_URL;
      collector.close();
    }
  });
}

test("with the application off, the command says how to start it and how to resume", () => {
  const out = spawnSync(process.execPath, [join(root, "omega-agent", "src", "main.ts"), "--folder", folder, "Compare"],
    { encoding: "utf8", timeout: 30_000, env: { ...process.env, DP_API_URL: "http://127.0.0.1:9", DP_AGENT_STATE: join(work, "state7") } });
  assert.equal(out.status, 1);
  assert.match(out.stderr, /not running at http:\/\/127\.0\.0\.1:9/);
  assert.match(out.stderr, /npm run agent -- --resume/);
  assert.doesNotMatch(out.stderr, /at TCPConnectWrap|triggerUncaughtException/);
});

// A model that works for a few steps and then reports that its allowance is used up.
function runsOut(id: string, after: number, status = 429) {
  const model = plan();
  return { ...model, id, async generate(request: any, ...rest: any[]) {
    if (request.messages.filter((m: any) => m.role === "tool").length >= after) {
      throw Object.assign(new Error("You exceeded your current quota."), { status });
    }
    return (model.generate as any)(request, ...rest);
  } } as typeof model;
}

test("when one model runs out, the next carries on and nothing is done twice", async () => {
  const lines: string[] = [], job = { id: "9999aaaa", task: "t", folder };
  const out = await runJob(job, { state: join(work, "state8"), apiUrl: url, retryDelays: [],
    providers: [runsOut("first-model", 4), { ...plan(), id: "second-model" }], log: (l) => lines.push(l) });
  assert.equal(out.model, "second-model");
  assert.match(lines.join("\n"), /first-model stopped \(429\).*second-model/);
  const api = createApi(url, {});
  assert.equal((await api.call("GET", `/api/events/${out.purchaseId}`)).document_list.length, 2);
  assert.match(report(out).join("\n"), /second-model/);
});

test("when every model fails, the last reason is given", async () => {
  await assert.rejects(runJob({ id: "9999bbbb", task: "t", folder }, { state: join(work, "state9"), apiUrl: url, retryDelays: [0],
    providers: [runsOut("first-model", 0, 401), runsOut("second-model", 0)], log: () => {} }), /current quota/);
});

test("a list of real model names is tried in order, each at its own provider", async () => {
  const real = globalThis.fetch, hosts: string[] = [];
  process.env.GEMINI_API_KEY ??= "test-not-a-key";
  process.env.GROQ_API_KEY ??= "test-not-a-key";
  globalThis.fetch = (async (input: any, init: any) => {
    const target = new URL(String(input?.url ?? input));
    if (target.hostname === "127.0.0.1") return real(input, init);
    hosts.push(target.hostname);
    return new Response('{"error":{"message":"no"}}', { status: 400 });  // nothing leaves the machine
  }) as typeof fetch;
  try {
    await assert.rejects(runJob({ id: "9999cccc", task: "t", folder },
      { state: join(work, "state10"), apiUrl: url, model: " gemini:gemini-3.8-flash, groq:openai/gpt-oss-120b ,", retryDelays: [], log: () => {} }));
  } finally {
    globalThis.fetch = real;
  }
  assert.deepEqual([...new Set(hosts)], ["generativelanguage.googleapis.com", "api.groq.com"]);
});

test("a run that never opened a purchase says nothing was checked", () => {
  const text = report({ summary: "I could not open it.", status: { ready: false, checks: [] } }).join("\n");
  assert.match(text, /No purchase was created, so nothing was checked/);
});
