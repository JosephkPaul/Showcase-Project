import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import type { Case } from "../src/api";
import { App } from "../src/App";
import { About } from "./About";
import { answer } from "./server";

afterEach(() => vi.unstubAllGlobals());

test("has the 20 warnings of the real system", async () => {
  const cases: Case[] = await (await answer("/api/cases")).json();
  expect(cases.map((one) => one.place)).toEqual(Array.from({ length: 20 }, (_, at) => at + 1));
  expect(cases[2]).toMatchObject({ make: "HONDA", model: "ODYSSEY", last_3_months: 40 });
  expect(cases[2].reasons[0]).toBe("how new the vehicle is");
  expect(cases[2].context).toMatchObject({ investigation: "EA26007", model_years: [2023, 2024, 2025, 2026] });
  expect(cases[4].context.built).toBeUndefined();
});

test("a visitor investigates and decides without any server", async () => {
  const wait = globalThis.setTimeout;
  vi.stubGlobal("fetch", answer);
  vi.stubGlobal("setTimeout", (go: () => void, time = 0) => wait(go, time / 500));
  render(<App intro={<About />} />);
  await vi.waitFor(() => screen.getByText("Which car part will be recalled next?"));

  fireEvent.click(await vi.waitFor(() => screen.getAllByText("2026 Honda Odyssey")[0]));
  fireEvent.click(await vi.waitFor(() => screen.getByText("Let the agents investigate")));
  await vi.waitFor(() => screen.getByText(/This is a recording/), 3000);
  expect(document.querySelectorAll("mark").length).toBeGreaterThan(2);

  fireEvent.change(screen.getByRole("textbox"), { target: { value: "It can stop in traffic." } });
  fireEvent.click(screen.getByText("Open an investigation"));
  await vi.waitFor(() => screen.getByText(/It can stop in traffic/));
  expect(screen.getByText("visitor", { selector: "strong" })).toBeTruthy();
});
