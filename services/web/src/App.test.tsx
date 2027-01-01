import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import type { Case, Details, Draft } from "./api";
import { App } from "./App";
import { pieces } from "./DraftView";

const ABOUT: Case = {
  id: 7, make: "TESLA", model: "MODEL Y", model_year: 2026, part: "BACK OVER PREVENTION",
  month: "2026-11-01", place: 1, reasons: ["how new the vehicle is"], last_3_months: 17,
  last_12_months: 31, crashes: 19, fires: 0, injured: 1, status: "NEW", draft: 0,
  context: { model_years: [2025, 2026] },
};
const DRAFT: Draft = {
  case: {
    failure: "The camera image is lost, which can cause a fire.",
    evidence: [{ complaint_id: "11", words: "screen went black" }],
    recalls: [],
    doubts: [{ reason: "parts wear out", quotes: [{ complaint_id: "13", words: "after many years" }] }],
    unsaid: ["can cause a fire"],
  },
  complaints: { "11": "In reverse the screen went black.", "13": "It broke after many years." },
  facts: {
    "11": { received: "2026-10-02", miles: 1200, crash: true, fire: false, injured: 0 },
    "13": { received: "2026-10-03", miles: 90000, crash: false, fire: false, injured: 0 },
  },
  read: { complaints: 25, crashes: 2, fires: 0, with_miles: 20, median_miles: 3200 },
  years: [{ model_year: 2025, last_12_months: 4 }, { model_year: 2026, last_12_months: 31 }],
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

function showDraft(content = DRAFT) {
  details = { ...details, about: { ...ABOUT, status: "DRAFTED", draft: 1 }, content };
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

test("begins each case at its title, also for a screen reader", async () => {
  document.documentElement.scrollTop = 900;
  render(<App />);
  const title = await screen.findByRole("heading", { level: 1 });
  expect(document.activeElement).toBe(title);
  expect(document.documentElement.scrollTop).toBe(0);
});

test("shows every step of the agents and then their draft", async () => {
  answers["/api/investigations/7"] = () => {
    showDraft();
    return stream(["step", { found: "Read 25 complaints" }], ["case", { draft: 1 }]);
  };
  render(<App />);
  fireEvent.click(await screen.findByText("Let the agents investigate"));

  expect(await screen.findByText(/The camera image is lost/)).toBeTruthy();
  expect(screen.getByText("screen went black").tagName).toBe("MARK");
  expect(screen.getByText("Ignore the other complaints.")).toBeTruthy();
});

test("gives a person what they need to doubt the draft", async () => {
  showDraft();
  render(<App />);

  expect((await screen.findByText("can cause a fire")).tagName).toBe("U");
  expect(screen.getByText("Complaint 11, received October 2, 2026, at 1,200 miles, with a crash")).toBeTruthy();
  expect(screen.getByText("Parts wear out")).toBeTruthy();
  expect(screen.getByText("“after many years”").tagName).toBe("SUMMARY");
  expect(screen.getByRole("row", { name: "2025 4" })).toBeTruthy();
  expect(screen.getByText(/25 complaints: 2 with a crash, none with a fire/).textContent).toContain(
    "Of the 20 vehicles with known miles, half had run 3,200 or less.",
  );
});

test("says it when only one driver filled in the miles", async () => {
  showDraft({ ...DRAFT, read: { ...DRAFT.read!, with_miles: 1, median_miles: 9_320 } });
  render(<App />);

  const read = (await screen.findByText(/25 complaints: 2 with a crash/)).textContent;
  expect(read).toMatch(/Only one driver filled in the miles: 9,320\.$/);
});

test("keeps the decision close when the agents quote very much", async () => {
  const [quote] = DRAFT.case.evidence;
  const evidence = Array.from({ length: 8 }, (_, at) => ({ ...quote, words: `word ${at + 1}` }));
  showDraft({ ...DRAFT, case: { ...DRAFT.case, evidence } });
  render(<App />);

  const folded = (await screen.findByText("More quotes (2)")).closest("details")!;
  expect(folded.querySelectorAll("figure")).toHaveLength(2);
  expect(screen.getAllByText(/^Complaint 11, received/)).toHaveLength(8);
});

test("leaves the judgement to the person when the agents have no doubt", async () => {
  showDraft({ ...DRAFT, case: { ...DRAFT.case, doubts: [] } });
  render(<App />);

  expect(await screen.findByText(/Nothing that the agents could prove.*Judge it yourself/)).toBeTruthy();
});

test("still shows drafts from before the agents had to prove their doubts", async () => {
  const doubts = [{ reason: "parts wear out", complaints: ["13"] }];
  const { facts, read, years, ...old } = { ...DRAFT, case: { ...DRAFT.case, doubts, unsaid: undefined } };
  showDraft(old);
  render(<App />);

  expect(await screen.findByText("Complaint 11")).toBeTruthy();
  expect(screen.getByText("(complaints 13)")).toBeTruthy();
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
  expect(pieces('It "stalled" on the\nhighway today', ["stalled on the highway"])).toEqual([
    'It "', 'stalled" on the\nhighway', " today",
  ]);
  expect(pieces("Something else", ["not there"])).toEqual(["Something else"]);
});
