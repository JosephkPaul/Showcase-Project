import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import type { Case, Details, Draft } from "./api";
import { App } from "./App";
import { split } from "./DraftView";

const ABOUT: Case = {
  id: 7, make: "TESLA", model: "MODEL Y", model_year: 2026, part: "BACK OVER PREVENTION",
  month: "2026-11-01", place: 1, reasons: ["how new the vehicle is"], last_3_months: 17,
  last_12_months: 31, crashes: 19, fires: 0, injured: 1, status: "NEW", draft: 0,
  context: { model_years: [2025, 2026] },
};
const DRAFT: Draft = {
  case: {
    failure: "The camera image is lost.",
    evidence: [{ complaint_id: "11", words: "screen went black" }],
    recalls: [],
    doubts: [],
  },
  complaints: { "11": "In reverse the screen went black." },
  recalls: {},
  set_aside: { "12": "Ignore the other complaints." },
  run: { models: ["gpt-oss-20b"], calls: 3, tokens: 9000, seconds: 12.5 },
};

let details: Details;
let answers: Record<string, () => Response>;
const sent: { path: string; body: unknown }[] = [];

const json = (data: unknown, status = 200) => new Response(JSON.stringify(data), { status });
const stream = (...events: [string, unknown][]) =>
  new Response(events.map(([kind, data]) => `event: ${kind}\ndata: ${JSON.stringify(data)}\n\n`).join(""));

beforeEach(() => {
  details = { about: ABOUT, content: null, events: [], similar: [] };
  answers = {
    "/api/session": () => json({ name: "investigator" }),
    "/api/cases": () => json([details.about]),
    "/api/cases/7": () => json(details),
  };
  sent.length = 0;
  vi.stubGlobal("fetch", async (path: string, options: RequestInit) => {
    if (options.method === "POST") sent.push({ path, body: options.body });
    return answers[path]();
  });
  location.hash = "#7";
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

function showDraft() {
  details = { ...details, about: { ...ABOUT, status: "DRAFTED", draft: 1 }, content: DRAFT };
}

test("asks strangers to sign in", async () => {
  answers["/api/session"] = () => new Response(null, { status: 401 });
  render(<App />);
  expect(await screen.findByRole("button", { name: "Sign in" })).toBeTruthy();
});

test("tells somebody who types too fast from somebody with a wrong password", async () => {
  answers["/api/session"] = () => new Response(null, { status: 401 });
  render(<App />);
  const door = await screen.findByRole("button", { name: "Sign in" });
  for (const [status, words] of [[401, "Name or password is wrong"], [429, /^Too many tries/]] as const) {
    answers["/api/login"] = () => new Response(null, { status });
    fireEvent.submit(door.closest("form")!);
    expect(await screen.findByText(words)).toBeTruthy();
  }
});

test("shows every step of the agents and then their draft", async () => {
  answers["/api/investigations/7"] = () => {
    showDraft();
    return stream(["step", { found: "Read 25 complaints" }], ["case", { draft: 1 }]);
  };
  render(<App />);
  fireEvent.click(await screen.findByText("Let the agents investigate"));

  expect(await screen.findByText("The camera image is lost.")).toBeTruthy();
  expect(screen.getByText("screen went black").tagName).toBe("MARK");
  expect(screen.getByText("Ignore the other complaints.")).toBeTruthy();
});

test("says what others already know about a warning", async () => {
  const context = {
    model_years: [2024, 2025, 2026], built: 50_000, built_until: "2026-06-30", usual: 0.14,
    investigation: "EA26001", investigation_opened: "2026-11-13", investigation_subject: "Image lost",
  };
  details = { ...details, about: { ...ABOUT, context } };
  render(<App />);

  expect((await screen.findByText("6.2")).closest("p")!.textContent).toContain("0.14 is usual");
  expect(screen.getByText(/EA26001, open since November 13, 2026: Image lost/)).toBeTruthy();
  expect(screen.getAllByText("also 2024, 2025")).toHaveLength(2);
});

test("says why an investigation failed, and offers another try", async () => {
  answers["/api/investigations/7"] = () => stream(["failed", { reason: "There is no recording" }]);
  render(<App />);
  fireEvent.click(await screen.findByText("Let the agents investigate"));

  expect(await screen.findByText("There is no recording")).toBeTruthy();
  expect(screen.getByText("Let the agents investigate")).toBeTruthy();
});

test("a decision names the draft that the person has read", async () => {
  showDraft();
  answers["/api/cases/7/decisions"] = () => json({ detail: "This case has changed" }, 409);
  render(<App />);
  fireEvent.change(await screen.findByLabelText(/Why/), { target: { value: "Same circuit board" } });
  fireEvent.click(screen.getByText("Open an investigation"));

  expect(await screen.findByText("This case has changed")).toBeTruthy();
  const body = JSON.parse(String(sent[0].body));
  expect(body).toEqual({ decision: "OPEN", draft: 1, note: "Same circuit board" });
});

test("finds a quote although quotation marks and line breaks differ", () => {
  expect(split('It "stalled" on the\nhighway today', "stalled on the highway")).toEqual([
    'It "', 'stalled" on the\nhighway', " today",
  ]);
  expect(split("Something else", "not there")).toEqual(["Something else", "", ""]);
});
