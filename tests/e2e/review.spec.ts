import { expect, test } from "@playwright/test";

test("a new workspace adds an approver, records requirements and enters scores", async ({ page }, info) => {
  test.skip(info.project.name !== "chromium-desktop", "One browser is enough for these forms");
  const stamp = Date.now().toString(36);
  await page.goto("/");
  await page.getByRole("button", { name: "Create profile" }).click();
  await page.getByLabel("Display name").fill("Sample Buyer");
  await page.getByLabel("Username").fill("buyer_" + stamp);
  await page.getByLabel(/Password/).fill("a-long-test-password-1");
  await page.getByRole("button", { name: "Create my profile" }).click();
  await page.waitForFunction(() => !!sessionStorage.getItem("dp-session"));

  await page.goto("/settings");
  await page.getByLabel("Display name").fill("Sample Approver");
  await page.getByLabel("Username").fill("approver_" + stamp);
  await page.getByLabel(/Password/).fill("a-long-test-password-2");
  await page.getByRole("button", { name: "Add person" }).click();
  await expect(page.getByText(`Sample Approver (approver_${stamp}): approver`)).toBeVisible();

  const id = await page.evaluate(async () => {
    const token = JSON.parse(sessionStorage.getItem("dp-session")!).token;
    const headers = { Authorization: `Bearer ${token}`, "Content-Type": "application/json" };
    const post = (path: string, body: unknown) =>
      fetch("http://localhost:8000" + path, { method: "POST", headers, body: JSON.stringify(body) }).then((r) => r.json());
    const ev = await post("/api/events", { title: "Forms", requirement: "We need a data platform with support for three years." });
    await post(`/api/events/${ev.id}/suppliers`, { name: "Acme" });
    return ev.id;
  });

  await page.goto(`/events/${id}/documents`);
  page.once("dialog", (d) => d.accept("Saw their certificate."));
  await page.getByLabel("Acme requirements").selectOption("confirmed");
  await expect(page.getByRole("status").filter({ hasText: "Recorded." })).toBeVisible();

  await page.goto(`/events/${id}/setup`);
  await page.getByLabel("Decision method").selectOption("weighted");
  const score = page.getByRole("spinbutton", { name: /Acme .* score/ }).first();
  await score.fill("7");
  await page.getByRole("button", { name: "Save changes" }).click();
  await expect(page.getByText("Saved as a new criteria version.")).toBeVisible();
  await expect(score).toHaveValue("7");
});

test("contract terms say plainly when no model is configured", async ({ page }, info) => {
  test.skip(info.project.name !== "chromium-desktop", "One browser is enough for this screen");
  await page.goto("/");
  await page.getByRole("button", { name: "Try the demo" }).click();
  await page.getByRole("button", { name: /Continue as Priya/ }).click();
  await page.getByRole("button", { name: "Start the demonstration" }).click();
  await page.waitForURL(/events\/\d+$/, { timeout: 60_000 });
  const id = page.url().match(/events\/(\d+)/)![1];
  await page.goto(`/events/${id}/documents`);
  await expect(page.getByRole("heading", { name: "Contract terms" })).toBeVisible();
  await expect(page.getByText("Not switched on. It needs a Claude API key on the server.")).toBeVisible();

  // what a finished reading looks like, with the server answer stood in
  await page.route(`**/api/events/${id}/terms`, (route) => route.fulfill({ json: { available: true, stale: true, review: {
    created_by: "Priya", created_at: "2027-01-01T10:00:00Z", suppliers: [
      { supplier: "Supplier A", status: "completed", terms: [{ kind: "renewal", label: "Renewal", document: "quote.pdf", locator: "page 2",
        quote: "This agreement renews automatically for successive 12 month periods.", question: "How much notice stops the renewal?" }] },
      { supplier: "Supplier B", status: "incomplete", terms: [] }] } } }));
  await page.reload();
  const terms = page.getByRole("region", { name: "Contract terms" });
  await expect(terms).toContainText("This agreement renews automatically");
  await expect(terms).toContainText("quote.pdf, page 2");
  await expect(terms).toContainText("The documents have changed since these terms were read.");
  await expect(terms).toContainText("The reading did not finish.");
  await terms.screenshot({ path: "test-results/contract-terms.png" });
});

test("the checks before approval show what is outstanding and what would change the answer", async ({ page }, info) => {
  test.skip(info.project.name !== "chromium-desktop", "One browser is enough for this screen");
  await page.goto("/");
  await page.getByRole("button", { name: "Try the demo" }).click();
  await page.getByRole("button", { name: /Continue as Priya/ }).click();
  await page.getByRole("button", { name: "Start the demonstration" }).click();
  await page.waitForURL(/events\/\d+$/, { timeout: 60_000 });
  const panel = page.getByRole("region", { name: "Before you approve" });
  await panel.getByRole("button", { name: "Run the checks" }).click();
  await expect(panel.getByRole("status")).toHaveText("Not ready for approval yet.");
  await expect(panel).toContainText("A supplier is recommended: Needs attention");
  await expect(panel).toContainText("Over other contract lengths:");
  await panel.locator("summary").first().click();
  await panel.screenshot({ path: "test-results/assurance.png" });
});

test("an issued request shows as approved on the setup screen", async ({ page }, info) => {
  test.skip(info.project.name !== "chromium-desktop", "One browser is enough for this screen");
  await page.goto("/");
  await page.getByRole("button", { name: "Try the demo" }).click();
  await page.getByRole("button", { name: /Continue as Priya/ }).click();
  await page.getByRole("button", { name: "Start the demonstration" }).click();
  await page.waitForURL(/events\/\d+$/, { timeout: 60_000 });
  await page.goto(page.url() + "/setup");
  await expect(page.getByRole("link", { name: "Continue to supplier quotes" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Approve request" })).toHaveCount(0);
});
