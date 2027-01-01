import { EventSourceParserStream } from "eventsource-parser/stream";

export type Status = "NEW" | "DRAFTED" | "SENT_BACK" | "OPENED" | "CLOSED";
export type Decision = "OPEN" | "CLOSE" | "SEND_BACK";

export interface Case {
  id: number;
  make: string;
  model: string;
  model_year: number;
  part: string;
  month: string;
  place: number;
  reasons: string[];
  last_3_months: number;
  last_12_months: number;
  crashes: number;
  fires: number;
  injured: number;
  status: Status;
  draft: number;
  context: Context;
}

/** Facts for a person. They do not change the order of the list, and each one can be missing. */
export interface Context {
  /** All model years that this warning covers. The numbers are about `model_year`. */
  model_years?: number[];
  built?: number;
  built_until?: string;
  /** Complaints in 12 months for 10,000 vehicles, over all vehicles of this model year. */
  usual?: number;
  investigation?: string;
  investigation_opened?: string;
  investigation_subject?: string;
}

export interface Quote {
  complaint_id: string;
  words: string;
}

/** What the driver filled in besides the text. */
export interface Facts {
  received: string;
  miles: number | null;
  crash: boolean;
  fire: boolean;
  injured: number;
}

/** All complaints that were read, counted. No model is involved in these numbers. */
export interface Read {
  complaints: number;
  crashes: number;
  fires: number;
  with_miles: number;
  median_miles: number | null;
}

/** Nobody changes an old draft, so the page can also show those from before January 2027. They
 * have no facts, no numbers, no years and no check of the claims, and their doubts only name
 * complaints. */
export interface Draft {
  case: {
    failure: string;
    evidence: Quote[];
    recalls: { campaign: string; same_failure: boolean }[];
    doubts: { reason: string; quotes?: Quote[]; complaints?: string[] }[];
    unsaid?: string[];
  };
  complaints: Record<string, string>;
  facts?: Record<string, Facts>;
  read?: Read;
  years?: { model_year: number; last_12_months: number }[];
  recalls: Record<string, { text: string; where: string }>;
  set_aside: Record<string, string>;
  run: { models: string[]; calls: number; tokens: number; seconds: number };
  recorded?: { on: string; note: string };
}

export interface Details {
  about: Case;
  content: Draft | null;
  events: { at: string; actor: string; action: string; draft: number; note: string | null }[];
  similar: (Pick<Case, "id" | "make" | "model" | "model_year" | "part" | "status"> & {
    failure: string;
    note: string;
  })[];
}

/** The message is meant for the person. */
export class Problem extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
  }
}

/** Our server puts this value into a cookie. Another website cannot read it, so sending it back
 * proves that the request comes from this page. */
function proof(): Record<string, string> {
  const value = document.cookie.match(/(?:^|; )XSRF-TOKEN=([^;]*)/)?.[1];
  return value ? { "X-XSRF-TOKEN": decodeURIComponent(value) } : {};
}

async function send(path: string, options: RequestInit = {}): Promise<Response> {
  const response = await fetch(path, { ...options, headers: { ...proof(), ...options.headers } });
  if (!response.ok) {
    const answer = await response.json().catch(() => ({}));
    throw new Problem(answer.detail ?? "The server does not answer. Please try again", response.status);
  }
  return response;
}

const read = async <T>(path: string): Promise<T> => (await send(path)).json();

export const whoAmI = () => read<{ name: string }>("/api/session");
export const allCases = () => read<Case[]>("/api/cases");
export const oneCase = (id: number) => read<Details>(`/api/cases/${id}`);

export const signIn = (username: string, password: string) =>
  send("/api/login", { method: "POST", body: new URLSearchParams({ username, password }) });

export const signOut = () => send("/api/logout", { method: "POST" });

export async function decide(id: number, decision: Decision, draft: number, note: string) {
  const response = await send(`/api/cases/${id}/decisions`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ decision, draft, note }),
  });
  return (await response.json()) as Details;
}

/** Calls `onStep` for every step of the agents, and ends when their draft is saved. */
export async function investigate(id: number, onStep: (found: string) => void): Promise<void> {
  const response = await send(`/api/investigations/${id}`, { method: "POST" });
  const events = response
    .body!.pipeThrough(new TextDecoderStream())
    .pipeThrough(new EventSourceParserStream())
    .getReader();
  for (;;) {
    const { value, done } = await events.read();
    if (done) throw new Problem("The connection was lost. Please try again", 0);
    const data = JSON.parse(value.data);
    if (value.event === "step") onStep(data.found);
    if (value.event === "failed") throw new Problem(data.reason, 0);
    if (value.event === "case") return;
  }
}
