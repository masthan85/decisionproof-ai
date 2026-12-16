import { expect, test } from "@playwright/test";

test("buyer can inspect and filter the commercial run", async ({page}) => {
  await page.goto("/");
  await page.getByRole("button",{name:/Choose a demo role/}).click();
  await page.getByRole("button", {name: /Continue as Priya/}).click();
  await page.waitForURL(/events$/);
  await page.goto("/reliability");
  const panel = page.getByRole("region", {name: "Commercial decision checks"});
  await expect(panel).toBeVisible();
  await panel.getByText(/Compare the original pricing failures/).click();
  const comparison = panel.locator("details tbody tr").filter({hasText: "per office for 3 offices"});
  await expect(comparison).toContainText("£148,000.00");
  await expect(comparison).toContainText("£154,000.00");
  await expect(comparison).toContainText("Supplier A");
  await panel.getByText(/Compare the original pricing failures/).click();
  const filter = panel.getByLabel("Show cases");
  await filter.selectOption("reply");
  await expect(panel.getByText("reply | £3,000 per office for 3 offices", {exact:true})).toBeVisible();
  await expect(panel.getByText(/^quote \|/)).toHaveCount(0);
  await filter.selectOption("quote");
  await expect(panel.getByText(/^reply \|/)).toHaveCount(0);
  await expect(panel.getByText("quote | Migration unpriced")).toBeVisible();
  await filter.selectOption("failed");
  await expect(panel.getByRole("cell", {name:"Pass", exact:true})).toHaveCount(0);
});
