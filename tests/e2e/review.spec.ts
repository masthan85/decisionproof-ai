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
