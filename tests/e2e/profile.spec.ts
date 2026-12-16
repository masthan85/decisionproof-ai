import {test,expect} from "@playwright/test";
import {randomUUID} from "node:crypto";

test("new buyer starts empty and resumes a saved purchase",async({page})=>{
  const name="trial_"+randomUUID().slice(0,10);
  const pw=randomUUID();
  await page.goto("/");
  await page.getByRole("button",{name:"Create profile"}).click();
  const form=page.getByRole("dialog");
  await form.getByLabel("Display name").fill("Test buyer");
  await form.getByLabel("Username").fill(name);
  await form.getByLabel(/Password/).fill(pw);
  await form.getByText("Create my profile").click();
  await expect(page.getByText("Welcome, Test buyer")).toBeVisible();
  await page.getByText("My workspace").click();
  await expect(page.getByText("No purchases yet.")).toBeVisible();
  await page.getByRole("button",{name:/Create new/}).click();
  await page.getByRole("button",{name:"CRM software"}).click();
  await page.getByRole("button",{name:/Create purchase/}).click();
  await expect(page.getByRole("navigation",{name:"Purchase stages"})).toBeVisible();
  if ((page.viewportSize()?.width ?? 1000) <= 740) await page.getByRole("button",{name:"Menu",exact:true}).click();
  await page.getByRole("button",{name:"Sign out"}).click();
  await page.getByRole("button",{name:"Sign in",exact:true}).click();
  await form.getByLabel("Username").fill(name);
  await form.getByLabel(/Password/).fill(pw);
  await form.getByRole("button",{name:"Sign in",exact:true}).click();
  await page.getByText("My workspace").click();
  await expect(page.getByRole("link",{name:"CRM software"})).toBeVisible();
});
