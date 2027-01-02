// The DecisionProof API as the buyer sees it. There are deliberately no approval or award calls here.
export type Api = ReturnType<typeof createApi>;

export function createApi(base: string, env: Record<string, string | undefined> = process.env) {
  let token = "";
  let signingIn: Promise<void> | undefined;  // calls made at once share one sign-in, or each would end the last
  async function call(method: string, path: string, body?: unknown, signedIn = true): Promise<any> {
    if (signedIn && !token) await (signingIn ??= signIn().finally(() => { signingIn = undefined; }));
    const form = body instanceof FormData;
    const response = await fetch(base + path, {
      method,
      headers: { ...(token ? { authorization: `Bearer ${token}` } : {}), ...(body && !form ? { "content-type": "application/json" } : {}) },
      body: body ? (form ? body : JSON.stringify(body)) : undefined,
      signal: AbortSignal.timeout(180_000),
    });
    const text = await response.text();
    if (!response.ok) throw new Error(`${method} ${path} returned ${response.status}: ${text.slice(0, 300)}`);
    return JSON.parse(text);
  }
  async function signIn() {
    if (env.DP_USERNAME && env.DP_PASSWORD) {
      token = (await call("POST", "/api/auth/local/login", { username: env.DP_USERNAME, password: env.DP_PASSWORD }, false)).token;
      return;
    }
    const people = await call("GET", "/api/auth/users", undefined, false);
    const buyer = people.find((p: any) => p.role === "buyer");
    token = (await call("POST", "/api/auth/login", { user_id: buyer.id }, false)).token;
  }
  return { call };
}
