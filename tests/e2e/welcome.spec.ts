import {test,expect} from "@playwright/test";

test("first purchase, water and other goods",async({page})=>{
  await page.goto("/");
  await expect(page.getByRole("heading",{name:"Welcome to DecisionProof"})).toBeVisible();
  await page.getByRole("button",{name:"24 bottles of mineral water"}).click();
  const status=page.getByRole("status");
  await expect(status).toContainText("£5.00");
  await page.getByLabel("Evian only").check();
  await expect(status).toContainText("Tesco and Morrisons");
  await expect(status).toContainText("£13.40");
  await page.getByLabel("Include delivery").check();
  await expect(status).toContainText("Enter each");
  for (const [shop,charge] of [["Tesco","4"],["Morrisons","2"],["Ocado","0"]]) await page.getByLabel(shop+" delivery").fill(charge);
  await expect(status).toContainText("Ocado · £15.00");
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBeTruthy();
  await page.getByRole("button",{name:"Coffee beans"}).click();
  await expect(page.getByText("Compare your own prices")).toBeVisible();
  await expect(page.getByText("£13.40")).toHaveCount(0);
  await page.getByLabel("Another supplier").fill("Local shop");
  await page.getByRole("button",{name:"Add to comparison"}).click();
  for (const [shop,price] of [["Tesco","4"],["Morrisons","2"],["Ocado","3"],["Local shop","1.50"]]) await page.getByLabel(shop+" unit price").fill(price);
  await expect(status).toContainText("Local shop · £1.50");
  await expect(page.getByRole("link",{name:/Search store/}).first()).toHaveAttribute("href",/Coffee%20beans/);
});
