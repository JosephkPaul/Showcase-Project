import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import type { Case } from "../src/api";
import { App } from "../src/App";
import { About, NextTest } from "./About";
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

test("counts how many published warnings came true", () => {
  const recalled = {
    place: 12, make: "JEEP", model: "GRAND CHEROKEE", model_year: 2025, part: "ENGINE",
    campaign: "27V001000", reported: "2027-01-14",
  };
  const list = { month: "2026-11-01", published_on: "2027-01-01", finished_on: "2027-12-01", warnings: 20 };
  render(<NextTest newest_recall="2027-01-20" lists={[{ ...list, recalled: [recalled] }]} />);
  expect(screen.getByText("So far: 1 of 20")).toBeTruthy();
  expect(screen.getByText(/2025 Jeep Grand Cherokee, engine/).textContent).toMatch("recall 27V001000 of January 14, 2027");
  expect(screen.getByRole("link", { name: "the 20 warnings of November 2026" })).toBeTruthy();
});

test("says the result when the twelve months are over", () => {
  const list = { month: "2026-11-01", published_on: "2027-01-01", finished_on: "2027-12-01", warnings: 20 };
  const { rerender } = render(<NextTest newest_recall="2027-11-30" lists={[{ ...list, recalled: [] }]} />);
  expect(screen.getByText("So far: 0 of 20")).toBeTruthy();
  rerender(<NextTest newest_recall="2027-12-01" lists={[{ ...list, recalled: [] }]} />);
  expect(screen.getByText("The result: 0 of 20").parentElement!.textContent).toMatch(
    "We counted how many of these parts were recalled before December 1, 2027.",
  );
});
