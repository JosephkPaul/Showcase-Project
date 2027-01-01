import type { Case, Status } from "./api";

export const STATUS: Record<Status, string> = {
  NEW: "New",
  DRAFTED: "Waits for a decision",
  SENT_BACK: "Sent back",
  OPENED: "Investigation open",
  CLOSED: "Closed",
};

export const ACTION: Record<string, string> = {
  WARNED: "put it on the list",
  DRAFTED: "wrote draft",
  SENT_BACK: "sent back draft",
  OPENED: "opened an investigation, based on draft",
  CLOSED: "closed the case, based on draft",
};

/** The agency writes names in capitals: "SILVERADO 1500". Short names such as "GMC" stay. */
const name = (words: string) =>
  words.replace(/[A-Z]{4,}/g, (word) => word[0] + word.slice(1).toLowerCase());

export const vehicle = (about: Pick<Case, "make" | "model" | "model_year">) =>
  `${about.model_year} ${name(about.make)} ${name(about.model)}`;

export const part = (words: string) => words[0] + words.slice(1).toLowerCase();

/** A warning can cover more model years than the one that it is named after: "also 2024, 2025". */
export function otherYears({ model_year, context }: Pick<Case, "model_year" | "context">): string {
  const others = (context.model_years ?? []).filter((year) => year !== model_year);
  return others.length ? `also ${others.join(", ")}` : "";
}

const date = (day: string, form: Intl.DateTimeFormatOptions) =>
  new Date(`${day}T12:00`).toLocaleDateString("en", form);

export const month = (on: string) => date(on, { month: "long", year: "numeric" });

export const day = (on: string) => date(on, { dateStyle: "long" });

export const moment = (at: string) =>
  new Date(at).toLocaleString("en", { dateStyle: "medium", timeStyle: "short" });
