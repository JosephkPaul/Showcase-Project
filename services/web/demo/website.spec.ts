import { expect, test } from "@playwright/test";
import { barriers } from "../e2e/barriers";

test("a visitor can investigate and decide in this browser", async ({ page }) => {
  const problems: string[] = [];
  page.on("pageerror", (problem) => problems.push(String(problem)));
  page.on("console", (message) => {
    if (message.type() === "error") problems.push(message.text());
  });

  await page.goto("/");
  await expect(page.getByText(/So far: \d+ of 20/)).toBeVisible();
  expect(await barriers(page)).toEqual([]);

  await page.getByRole("link", { name: "2026 Honda Odyssey" }).first().click();
  await page.getByRole("button", { name: "Let the agents investigate" }).click();
  await expect(page.getByText("This is a recording")).toBeVisible();
  await expect(page.locator("mark").first()).toBeVisible();
  expect(await barriers(page)).toEqual([]);

  await page.getByLabel("Why?").fill("It can stop in traffic.");
  await page.getByRole("button", { name: "Open an investigation" }).click();
  await expect(page.locator(".trail li").last()).toContainText("It can stop in traffic.");
  expect(problems).toEqual([]);
});
