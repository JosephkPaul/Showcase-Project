import type { Draft, Facts, Quote, Read } from "./api";
import { day } from "./words";

/** Cuts a text at its quotes, so that every second piece is a quote. Only letters and digits
 * count, as in `checks.py` of the agents. */
export function pieces(text: string, quotes: string[]): string[] {
  const found = quotes.map((quote) => (quote.match(/[a-z0-9]+/gi) ?? []).join("[^a-z0-9]+"));
  return found.length ? text.split(new RegExp(`(${found.join("|")})`, "i")) : [text];
}

function Marked({ text, quotes, as: Mark = "mark" }: { text: string; quotes: string[]; as?: "mark" | "u" }) {
  return pieces(text, quotes).map((piece, at) => (at % 2 ? <Mark key={at}>{piece}</Mark> : piece));
}

function filledIn({ received, miles, crash, fire, injured }: Facts): string {
  const facts = [
    `received ${day(received)}`,
    miles && `at ${miles.toLocaleString("en")} miles`,
    crash && "with a crash",
    fire && "with a fire",
    injured && `${injured} injured`,
  ];
  return facts.filter(Boolean).join(", ");
}

/** One draft had 16. The person should not have to scroll past all of them to decide. */
const QUOTES_SHOWN = 6;

function Complaint({ quote, draft }: { quote: Quote; draft: Draft }) {
  const number = quote.complaint_id;
  const facts = draft.facts?.[number];
  return (
    <figure>
      <blockquote>
        <Marked text={draft.complaints[number]} quotes={[quote.words]} />
      </blockquote>
      <figcaption>
        Complaint {number}
        {facts && `, ${filledIn(facts)}`}
      </figcaption>
    </figure>
  );
}

/** The quotes are a choice of the agents. These numbers are about every complaint that they read. */
function Together({ read }: { read: Read }) {
  const { complaints, crashes, fires, with_miles, median_miles } = read;
  const miles = median_miles?.toLocaleString("en");
  return (
    <p>
      The agents read {complaints} complaints: {crashes || "none"} with a crash, {fires || "none"} with a fire.
      {with_miles === 1 && ` Only one driver filled in the miles: ${miles}.`}
      {with_miles > 1 && ` Of the ${with_miles} vehicles with known miles, half had run ${miles} or less.`}
    </p>
  );
}

/** A mistake in the factory often hits one model year. What wears out hits the older ones too. */
function Years({ years, warned }: { years: NonNullable<Draft["years"]>; warned: number }) {
  const most = Math.max(1, ...years.map((year) => year.last_12_months));
  return (
    <table className="years">
      <tbody>
        {years.map(({ model_year, last_12_months }) => (
          <tr key={model_year} className={model_year === warned ? "warned" : ""}>
            <th scope="row">{model_year}</th>
            <td>
              <i style={{ width: `${(100 * last_12_months) / most}%` }} />
              {last_12_months}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function Recall({ campaign, same, recall }: { campaign: string; same: boolean; recall: Draft["recalls"][string] }) {
  return (
    <li>
      <a href={`https://www.nhtsa.gov/recalls?nhtsaId=${campaign}`}>{campaign}</a>{" "}
      <strong>{same ? "Same failure" : "Different failure"}</strong>, {recall.where}
      <p>{recall.text}</p>
    </li>
  );
}

export function DraftView({ draft, number, warned }: { draft: Draft; number: number; warned: number }) {
  const { case: found, read, years = [], recalls, set_aside, run, recorded } = draft;
  const unsaid = found.unsaid ?? [];
  const aside = Object.entries(set_aside);
  const complaint = (quote: Quote) => (
    <Complaint key={quote.complaint_id + quote.words} quote={quote} draft={draft} />
  );
  return (
    <section className="draft">
      <h2>Draft {number} by the agents</h2>
      {recorded && (
        <p className="recorded">
          This is a recording of a real investigation from {day(recorded.on)}. {recorded.note}
        </p>
      )}
      <p className="failure">
        <Marked text={found.failure} quotes={unsaid} as="u" />
      </p>
      {unsaid.length > 0 && (
        <p className="quiet">No driver who is quoted here says the underlined words. Please check them.</p>
      )}

      <h3>What drivers wrote</h3>
      {read && <Together read={read} />}
      {found.evidence.slice(0, QUOTES_SHOWN).map(complaint)}
      {found.evidence.length > QUOTES_SHOWN && (
        <details>
          <summary>More quotes ({found.evidence.length - QUOTES_SHOWN})</summary>
          {found.evidence.slice(QUOTES_SHOWN).map(complaint)}
        </details>
      )}

      {years.length > 1 && (
        <>
          <h3>Complaints about this part in 12 months, by model year</h3>
          <Years years={years} warned={warned} />
        </>
      )}

      <h3>Past recalls</h3>
      {found.recalls.length ? (
        <ul className="recalls">
          {found.recalls.map(({ campaign, same_failure }) => (
            <Recall key={campaign} campaign={campaign} same={same_failure} recall={recalls[campaign]} />
          ))}
        </ul>
      ) : (
        <p>None of those found describes the same failure.</p>
      )}

      <h3>What speaks against a safety defect</h3>
      {found.doubts.length ? (
        <ul>
          {found.doubts.map(({ reason, quotes = [], complaints }) => (
            <li key={reason}>
              {reason[0].toUpperCase() + reason.slice(1)}
              {complaints && <span className="quiet"> (complaints {complaints.join(", ")})</span>}
              {quotes.map((quote) => (
                <details key={quote.complaint_id + quote.words}>
                  <summary>“{quote.words}”</summary>
                  <Complaint quote={quote} draft={draft} />
                </details>
              ))}
            </li>
          ))}
        </ul>
      ) : (
        <p>
          Nothing that the agents could prove.
          {read && " Judge it yourself: the miles and the model years are above."}
        </p>
      )}

      {aside.length > 0 && (
        <>
          <h3>Set aside: these texts give orders to the reader</h3>
          {aside.map(([id, text]) => (
            <figure key={id} className="aside">
              <blockquote>{text}</blockquote>
              <figcaption>Complaint {id}. The agents did not use it. Please read it yourself.</figcaption>
            </figure>
          ))}
        </>
      )}

      <p className="quiet">
        {run.models.join(" and ")}, {run.calls} calls, {run.tokens.toLocaleString("en")} tokens,{" "}
        {run.seconds} seconds
      </p>
    </section>
  );
}
