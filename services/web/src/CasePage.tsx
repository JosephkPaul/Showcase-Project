import { type FormEvent, useEffect, useState } from "react";
import {
  type Case, type Decision, decide, type Details, investigate, oneCase, type Problem,
} from "./api";
import { DraftView } from "./DraftView";
import { ACTION, day, moment, month, otherYears, part, STATUS, vehicle } from "./words";

/** What others already know. It says nothing about what the drivers wrote. */
function Context({ last_12_months, context }: Case) {
  const { built, built_until, usual, investigation, investigation_opened } = context;
  const rounded = (rate: number) => rate.toLocaleString("en", { maximumSignificantDigits: 2 });
  return (
    <>
      {built && (
        <p>
          That is <strong>{rounded((last_12_months / built) * 10_000)}</strong> complaints in 12
          months for every 10,000 vehicles built. For this part, {rounded(usual!)} is usual for
          vehicles of the same model year.{" "}
          <span className="quiet">
            The makers reported {built.toLocaleString("en")} vehicles until {month(built_until!)}.
          </span>
        </p>
      )}
      {investigation && (
        <p className="known">
          <strong>The agency is already investigating this.</strong> {investigation}, open since{" "}
          {day(investigation_opened!)}: {context.investigation_subject}
        </p>
      )}
    </>
  );
}

function Investigate({ id, again, onDone }: { id: number; again: boolean; onDone: () => void }) {
  const [steps, setSteps] = useState<string[]>([]);
  const [running, setRunning] = useState(false);
  const [problem, setProblem] = useState("");

  async function start() {
    setRunning(true);
    setSteps([]);
    setProblem("");
    try {
      await investigate(id, (found) => setSteps((before) => [...before, found]));
      onDone();
    } catch (error) {
      setProblem((error as Problem).message);
      setRunning(false);
    }
  }

  return (
    <section className="investigate">
      {!running && (
        <button className="main" onClick={start}>
          {again ? "Let the agents try again" : "Let the agents investigate"}
        </button>
      )}
      <ol aria-live="polite">
        {steps.map((step, index) => (
          <li key={index}>{step}</li>
        ))}
        {running && <li className="working">Working</li>}
      </ol>
      <p role="alert">{problem}</p>
    </section>
  );
}

function Decide({ details, onDone }: { details: Details; onDone: (after: Details) => void }) {
  const [problem, setProblem] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const button = (event.nativeEvent as SubmitEvent).submitter as HTMLButtonElement;
    const note = String(new FormData(event.currentTarget).get("note"));
    try {
      // The number of the draft goes along, so nobody decides about a text they have not read.
      const { id, draft } = details.about;
      onDone(await decide(id, button.value as Decision, draft, note));
    } catch (error) {
      setProblem((error as Problem).message);
    }
  }

  return (
    <form className="decide" onSubmit={submit}>
      <h2>Your decision about draft {details.about.draft}</h2>
      <label>
        Why? This goes into the audit trail.
        <textarea name="note" rows={3} maxLength={2000} required />
      </label>
      <div>
        <button className="main" value="OPEN">Open an investigation</button>
        <button value="CLOSE">Close the case</button>
        <button value="SEND_BACK">Send back to the agents</button>
      </div>
      <p role="alert">{problem}</p>
    </form>
  );
}

function Trail({ events }: Pick<Details, "events">) {
  return (
    <section>
      <h2>Audit trail</h2>
      <ol className="trail">
        {events.map((event) => (
          <li key={event.at + event.action}>
            <time dateTime={event.at}>{moment(event.at)}</time>
            <span>
              <strong>{event.actor}</strong> {ACTION[event.action]} {event.draft || ""}
              {event.note && <q>{event.note}</q>}
            </span>
          </li>
        ))}
      </ol>
    </section>
  );
}

function Similar({ similar }: Pick<Details, "similar">) {
  if (!similar.length) return null;
  return (
    <section>
      <h2>Similar failures that were already decided</h2>
      <ul className="similar">
        {similar.map((one) => (
          <li key={one.id}>
            <a href={`#${one.id}`}>
              {vehicle(one)}, {part(one.part).toLowerCase()}
            </a>{" "}
            <span className={`status ${one.status}`}>{STATUS[one.status]}</span>
            <p>{one.failure}</p>
            <q>{one.note}</q>
          </li>
        ))}
      </ul>
    </section>
  );
}

/** The list is long, above all on a phone. A case begins at its title, for a screen reader too. */
function begin(title: HTMLElement | null) {
  title?.focus({ preventScroll: true });
  if (title) document.documentElement.scrollTop = 0;
}

export function CasePage({ id, onChange }: { id: number; onChange: () => void }) {
  const [details, setDetails] = useState<Details>();
  const [problem, setProblem] = useState("");
  const load = () => oneCase(id).then(setDetails, (error: Problem) => setProblem(error.message));

  useEffect(() => void load(), []);

  if (!details) return <p role="alert">{problem}</p>;
  const { about, content, events, similar } = details;
  const show = (after: Details) => {
    setDetails(after);
    onChange();
  };

  return (
    <article>
      <a className="back" href="#list">All cases</a>
      <h1 tabIndex={-1} ref={begin}>{vehicle(about)}</h1>
      <p className="part">
        {part(about.part)} <span className={`status ${about.status}`}>{STATUS[about.status]}</span>
        <small>{otherYears(about)}</small>
      </p>
      <dl>
        <div><dt>Complaints in 3 months</dt><dd>{about.last_3_months}</dd></div>
        <div><dt>In 12 months</dt><dd>{about.last_12_months}</dd></div>
        <div><dt>Crashes</dt><dd>{about.crashes}</dd></div>
        <div><dt>Fires</dt><dd>{about.fires}</dd></div>
        <div><dt>Injured people</dt><dd>{about.injured}</dd></div>
      </dl>
      <Context {...about} />
      <p className="quiet">Place {about.place} on the list because of: {about.reasons.join(", ")}.</p>

      {(about.status === "NEW" || about.status === "SENT_BACK") && (
        <Investigate
          key={about.draft}
          id={id}
          again={about.status === "SENT_BACK"}
          onDone={() => load().then(onChange)}
        />
      )}
      {content && <DraftView draft={content} number={about.draft} warned={about.model_year} />}
      <Similar similar={similar} />
      {about.status === "DRAFTED" && <Decide details={details} onDone={show} />}
      <Trail events={events} />
    </article>
  );
}
