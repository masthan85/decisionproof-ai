import {randomUUID} from "node:crypto";
import {test,expect} from "@playwright/test";

test("interactive example, both branches, history and help",async({page})=>{
  await page.goto("/");
  await expect(page.getByRole("heading",{level:1})).toHaveText(/Which quote is really cheaper\?/);
  for (const [width,height] of [[1440,970],[768,1024],[360,820]]) {
    await page.setViewportSize({width,height});
    await page.evaluate(()=>document.fonts.ready);
    expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBeTruthy();
    if(process.env.SHOT_DIR) await page.screenshot({path:process.env.SHOT_DIR+"/start-"+width+".png",fullPage:true,scale:"css"});
  }
  await page.getByRole("link",{name:"Start here ↓"}).click();
  await page.getByRole("link",{name:/Guide me/}).click();
  await page.getByText("Everyday products").click();
  await page.getByText("Yes, enter prices").click();
  await expect(page.getByText("Which product are you pricing?")).toBeVisible();
  await page.getByRole("button",{name:"12 bottles of Evian"}).click();
  await expect(page.getByText("Compare your own prices")).toBeVisible();
  await page.goBack();
  await page.getByText("Change my answer").click();
  await page.getByText("Software or services").click();
  await page.getByText("No, prepare a request").click();
  await expect(page.getByRole("heading",{name:"Prepare a request for quotes"})).toBeVisible();
  await page.getByRole("button",{name:"Create a workspace"}).click();
  await expect(page.getByRole("dialog")).toBeVisible();
  await page.keyboard.press("Escape");
  await page.getByRole("link",{name:"How it works"}).click();
  await page.getByText("What happens if a quote is incomplete?").click();
  await expect(page.getByText(/DecisionProof flags/)).toBeVisible();
});

test("business guidance carries the request into a new workspace",async({page})=>{
  await page.goto("/#guide");
  await page.getByText("Software or services").click();
  await page.getByText("No, prepare a request").click();
  await page.getByRole("button",{name:"Create a workspace"}).click();
  const form=page.getByRole("dialog");
  await form.getByLabel("Display name").fill("Sample team");
  await form.getByLabel("Username").fill("sample_"+randomUUID().slice(0,10));
  await form.getByLabel("Password",{exact:false}).fill(randomUUID());
  await form.getByText("Create my profile").click();
  await expect(page.getByRole("heading",{name:"Prepare a request"})).toBeVisible();
  await page.getByRole("button",{name:"Cloud hosting"}).click();
  await page.getByRole("button",{name:/Back to purchases/}).click();
  await expect(page.getByText("No purchases yet.")).toBeVisible();
  await page.goBack();
  await expect(page.getByLabel("Purchase name")).toHaveValue("Cloud hosting");
});

for (const [timezoneId,cheaper,tie,dearer] of [
  ["Europe/London","Caterer B is £750 cheaper","Both cost £1,500","Caterer A is £1,500 cheaper"],
  ["Asia/Kolkata","Caterer B is ₹30,000 cheaper","Both cost ₹60,000","Caterer A is ₹60,000 cheaper"],
]) test.describe(timezoneId,()=>{
  test.use({timezoneId});
  test("the caterer example starts in the local currency and can be switched",async({page})=>{
    await page.goto("/");
    const example=page.getByLabel("Interactive example");
    await expect(example).toContainText("Not known yet");
    for(const [guests,answer] of [["50",cheaper],["100",tie],["200",dearer]]){
      await example.getByRole("button",{name:guests,exact:true}).click();
      await expect(example).toContainText(answer);
    }
    await example.getByRole("button",{name:timezoneId==="Asia/Kolkata"?"£ Pounds":"₹ Rupees"}).click();
    await expect(example).toContainText(timezoneId==="Asia/Kolkata"?"Caterer A is £1,500 cheaper":"Caterer A is ₹60,000 cheaper");
  });
});
