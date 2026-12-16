import {test,expect} from "@playwright/test";

test("filter and search purchases, then restore the full list",async({page})=>{
  await page.goto("/");
  await page.getByRole("button",{name:/Choose a demo role/}).click();
  await page.getByRole("button",{name:"Continue as Priya"}).click();
  await page.waitForURL(/events$/);
  const filters=page.getByRole("group",{name:"Purchase status"});
  const empty=page.getByText("No purchases yet.");
  await expect(filters.or(empty)).toBeVisible();
  test.skip(await empty.isVisible(),"Requires an existing demo purchase");
  const initial=await page.locator(".purchase-list tbody tr").count();
  for(const name of ["In progress","Closed","Recheck","All"]){
    const button=filters.getByRole("button",{name:new RegExp("^"+name)});
    await button.click();
    await expect(button).toHaveAttribute("aria-pressed","true");
    const count=Number(await button.locator("span").innerText());
    await expect(page.locator(".purchase-list tbody tr")).toHaveCount(count);
  }
  await page.getByLabel("Find a purchase").fill("no matching purchase 0000");
  await expect(page.getByRole("status")).toContainText("No matching purchases");
  await page.getByLabel("Find a purchase").clear();
  await expect(page.locator(".purchase-list tbody tr")).toHaveCount(initial);
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBeTruthy();
  if(process.env.SHOT_DIR)await page.screenshot({path:process.env.SHOT_DIR+"/"+test.info().project.name+"-purchases.png",fullPage:true,scale:"css"});
});
