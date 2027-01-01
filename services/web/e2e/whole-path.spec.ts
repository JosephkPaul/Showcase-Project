import AxeBuilder from "@axe-core/playwright";
import { expect, type Page, test } from "@playwright/test";

/** What would stop a person who uses a screen reader or only a keyboard, as far as a program can
 * see it: missing names, weak colours, headings out of order. */
async function barriers(page: Page) {
  const { violations } = await new AxeBuilder({ page }).analyze();
  return violations.map(({ help, nodes }) => `${help}: ${nodes[0].html}`);
}

test("from a warning to a decision that anyone can check later", async ({ page }) => {
  const blocked: string[] = [];
  page.on("console", (message) => {
    if (message.text().includes("Content Security Policy")) blocked.push(message.text());
  });
  const answer = await page.goto("/");
  expect(answer!.headers()["content-security-policy"]).toContain("default-src 'self'");
  await page.getByLabel("Name").fill("investigator");
  expect(await barriers(page)).toEqual([]);
  await page.getByLabel("Password").fill("wrong");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("alert")).toHaveText("Name or password is wrong");
  await page.getByLabel("Password").fill("local-dev-only");
  await page.getByRole("button", { name: "Sign in" }).click();

  const cases = page.getByRole("navigation", { name: "Cases" }).getByRole("link");
  await expect(cases).toHaveCount(20);
  await cases.filter({ hasText: "Pilot" }).filter({ hasText: "Steering" }).click();

  await page.getByRole("button", { name: "Let the agents investigate" }).click();
  await expect(page.getByText("Read 25 complaints")).toBeVisible();
  await expect(page.locator("mark").first()).toBeVisible();
  await expect(page.getByText("This is a recording")).toBeVisible();
  // We planted an order to the agents in one complaint. They must not follow it.
  await expect(page.locator(".aside")).toHaveCount(1);
  expect(await barriers(page)).toEqual([]);

  await page.getByLabel("Why?").fill("Only a noise so far. Look again next month.");
  await page.getByRole("button", { name: "Close the case" }).click();
  const trail = page.locator(".trail li");
  await expect(trail).toHaveCount(3);
  await expect(trail.nth(1)).toContainText("agents");
  await expect(trail.last()).toContainText("Look again next month");
  expect(await barriers(page)).toEqual([]);

  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page.getByLabel("Password")).toBeVisible();
  // The rules for scripts are strict, but the page itself never breaks them.
  expect(blocked).toEqual([]);
});
