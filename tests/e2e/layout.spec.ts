import { expect, test, type Page } from "@playwright/test";

async function openMenu(page: Page) {
  if ((page.viewportSize()?.width ?? 1000) <= 740) await page.getByRole("button", { name: "Menu", exact: true }).click();
}

test("a purchase is five steps, and the decision screen keeps the detail closed", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: /Choose a demo role/ }).click();
  await page.getByRole("button", { name: /Continue as Priya/ }).click();
  await page.waitForURL("**/events");
  await page.getByRole("button", { name: "Start the demonstration" }).click();
  await page.waitForURL(/events\/\d+$/, { timeout: 60_000 });
  await expect(page.locator("#verdict")).toBeVisible();

  await openMenu(page);
  const menu = page.getByRole("navigation", { name: "Main" });
  for (const step of ["Request", "Agent run", "Decision", "Clarify and approve", "Reliability"])
    await expect(menu.getByRole("link", { name: step, exact: true })).toBeVisible();
  await expect(menu.getByRole("link", { name: "Challenge and risks" })).toBeVisible();
  await expect(menu.getByRole("link", { name: "Report and approval" })).toHaveCount(0);

  const activity = page.getByRole("heading", { name: "What the agents did in the last analysis" });
  await expect(activity).toBeHidden();
  await page.getByText("Checks and agent activity").click();
  await expect(activity).toBeVisible();

  // the headline price warning is said once
  await expect(page.getByText(/Supplier C appears £5,000 cheaper/).filter({ visible: true })).toHaveCount(1);

  await menu.getByRole("link", { name: "Clarify and approve", exact: true }).click();
  await page.waitForURL("**/clarifications");
  await openMenu(page);
  await expect(menu.getByRole("link", { name: "Report and approval" })).toBeVisible();
});
