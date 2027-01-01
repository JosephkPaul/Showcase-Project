import { expect, test } from "@playwright/test";
import { barriers } from "../e2e/barriers";

test("a visitor can investigate and decide in this browser", async ({ page, isMobile }) => {
  const problems: string[] = [];
  page.on("pageerror", (problem) => problems.push(String(problem)));
  page.on("console", (message) => {
    if (message.type() === "error") problems.push(message.text());
  });

  await page.goto("/");
  await expect(page.getByText(/So far: \d+ of 20/)).toBeVisible();
  expect(await barriers(page)).toEqual([]);

  if (isMobile) await page.getByRole("link", { name: "Choose a warning" }).click();
  await expect(page.getByRole("heading", { name: "Warnings of" })).toBeInViewport();
  const car = { name: "2026 Honda Odyssey" };
  await page.getByRole("link", car).first().click();
  await page.getByRole("button", { name: "Let the agents investigate" }).click();
  await expect(page.getByText("This is a recording")).toBeVisible();
  await expect(page.locator("mark").first()).toBeVisible();
  expect(await barriers(page)).toEqual([]);

  await page.getByLabel("Why?").fill("It can stop in traffic.");
  await page.getByRole("button", { name: "Open an investigation" }).click();
  await expect(page.locator(".trail li").last()).toContainText("It can stop in traffic.");

  // This case is long now, and the list on a phone is long, too. A case still begins at its title.
  await page.goBack();
  await page.getByRole("link", car).first().click();
  await expect(page.getByRole("heading", car)).toBeInViewport();
  expect(problems).toEqual([]);
});
