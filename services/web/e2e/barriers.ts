import AxeBuilder from "@axe-core/playwright";
import type { Page } from "@playwright/test";

/** What would stop a person who uses a screen reader or only a keyboard, as far as a program can
 * see it: missing names, weak colours, headings out of order. */
export async function barriers(page: Page) {
  const { violations } = await new AxeBuilder({ page }).analyze();
  return violations.map(({ help, nodes }) => `${help}: ${nodes[0].html}`);
}
