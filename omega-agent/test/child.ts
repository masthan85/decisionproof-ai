// Runs one job with the stand-in model in its own process, so the test can kill it.
import { loadJob, runJob } from "../src/run.ts";
import { plan } from "./provider.ts";

const [state, id, apiUrl, killAt] = process.argv.slice(2);
const out = await runJob(await loadJob(state, id), {
  state, apiUrl, log: () => {},
  provider: plan({ killAtTurn: killAt ? Number(killAt) : undefined }),
});
console.log(JSON.stringify(out));
