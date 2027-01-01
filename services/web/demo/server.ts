/** The public demonstration has no server. This file answers the requests of the page in the
 * browser: with the same warnings and the same recorded investigations as the real system, and
 * with the rules of its case service. It forgets everything when the page is loaded again. */
import sql from "../../case-service/src/main/resources/db/demo/R__demo_warnings.sql?raw";
import type { Case, Decision, Details, Draft, Status } from "../src/api";
import likeness from "./likeness.json";

interface Recording {
  recorded: NonNullable<Draft["recorded"]>;
  events: [after: number, kind: string, data: object][];
}

const recordings = import.meta.glob<Recording>("../../agent-api/recordings/*.json", {
  eager: true,
  import: "default",
});
const AFTER: Record<Decision, Status> = { OPEN: "OPENED", CLOSE: "CLOSED", SEND_BACK: "SENT_BACK" };
// Both numbers are those of the real system: recordings.py and Cases.java.
const SPEED = 2;
const SIMILAR = 0.88;

/** One row of the SQL file for each warning. The last columns are the context of a case. */
function warnings(): Case[] {
  const columns = sql.match(/INTO warnings \(([^)]*)\)/)![1].split(",").map((name) => name.trim());
  const values = [...sql.split("VALUES")[1].matchAll(/'((?:[^']|'')*)'|NULL|[\d.]+/g)].map(
    ([whole, text]) => text?.replaceAll("''", "'") ?? (whole === "NULL" ? undefined : Number(whole)),
  );
  return Array.from({ length: values.length / columns.length }, (_, row) => {
    const one = Object.fromEntries(
      columns.map((name, at) => [name, values[row * columns.length + at]]),
    ) as Record<string, string & number>;
    const { component_group, reasons, model_years, built, built_until, usual } = one;
    const { investigation, investigation_opened, investigation_subject } = one;
    return {
      ...one,
      id: one.place,
      part: component_group,
      reasons: JSON.parse(reasons) as string[],
      status: "NEW",
      draft: 0,
      context: {
        model_years: JSON.parse(model_years) as number[],
        ...{ built, built_until, usual, investigation, investigation_opened, investigation_subject },
      },
    };
  }) as unknown as Case[];
}

const now = () => new Date().toISOString();
const cases: Details[] = warnings().map((about) => ({
  about,
  content: null,
  events: [{ at: now(), actor: "recall-radar", action: "WARNED", draft: 0, note: null }],
  similar: [],
}));

/** The name of the recording, as in recordings.py: 2026-honda-odyssey-engine */
function nameOf({ model_year, make, model, part }: Case): string {
  const words = `${model_year} ${make} ${model} ${part}`.toLowerCase();
  return words.match(/[a-z0-9]+/g)!.join("-");
}

/** Cases that a person has decided, if the agents described nearly the same failure there. */
function similarTo(about: Case): Details["similar"] {
  const alike = (likeness as Record<string, Record<string, number>>)[nameOf(about)] ?? {};
  return cases
    .filter((other) => other.about.status === "OPENED" || other.about.status === "CLOSED")
    .filter((other) => (alike[nameOf(other.about)] ?? 0) >= SIMILAR)
    .map((other) => ({
      ...other.about,
      failure: other.content!.case.failure,
      note: other.events.at(-1)!.note!,
    }));
}

function change(one: Details, actor: string, status: Status, note: string | null) {
  one.about = { ...one.about, status };
  one.events = [
    ...one.events,
    { at: now(), actor, action: status, draft: one.about.draft, note },
  ];
}

/** Sends every step at its time, like the service. Then the draft belongs to the case. */
function investigate(one: Details): ReadableStream<Uint8Array> {
  const recording = recordings[`../../agent-api/recordings/${nameOf(one.about)}.json`];
  const bytes = new TextEncoder();
  const event = (kind: string, data: object) =>
    bytes.encode(`event: ${kind}\ndata: ${JSON.stringify(data)}\n\n`);
  return new ReadableStream({
    async start(out) {
      let before = 0;
      for (const [after, kind, data] of recording?.events ?? []) {
        await new Promise((go) => setTimeout(go, ((after - before) * 1000) / SPEED));
        before = after;
        if (kind === "case") {
          one.about = { ...one.about, draft: one.about.draft + 1 };
          one.content = { ...(data as Draft), recorded: recording.recorded };
          change(one, "agents", "DRAFTED", null);
        }
        out.enqueue(event(kind, kind === "case" ? { draft: one.about.draft } : data));
      }
      if (!recording) out.enqueue(event("failed", { reason: "There is no recording of this case" }));
      out.close();
    },
  });
}

const json = (data: unknown, status = 200) => Response.json(data, { status });

/** Takes the place of `fetch`. */
export async function answer(path: RequestInfo | URL, options?: RequestInit): Promise<Response> {
  const [, , kind, id, action] = String(path).split("/");
  if (kind === "session") return json({ name: "visitor" });
  if (!id) return json(cases.map((one) => one.about));
  const one = cases.find((found) => found.about.id === Number(id));
  if (!one) return json({ detail: "There is no such case" }, 404);
  if (kind === "investigations") return new Response(investigate(one));
  if (action === "decisions") {
    const made = JSON.parse(String(options!.body)) as { decision: Decision; note: string };
    change(one, "visitor", AFTER[made.decision], made.note);
  }
  return json({ ...one, similar: one.content ? similarTo(one.about) : [] });
}
