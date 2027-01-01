import type { Draft } from "./api";
import { day } from "./words";

/** Only letters and digits count, as in `checks.py` of the agents. */
export function split(text: string, quote: string): [string, string, string] {
  const words = quote.match(/[a-z0-9]+/gi) ?? [];
  const found = new RegExp(words.join("[^a-z0-9]+"), "i").exec(text);
  if (!found) return [text, "", ""];
  const end = found.index + found[0].length;
  return [text.slice(0, found.index), found[0], text.slice(end)];
}

function Complaint({ id, text, quote }: { id: string; text: string; quote: string }) {
  const [before, marked, after] = split(text, quote);
  return (
    <figure>
      <blockquote>
        {before}
        <mark>{marked}</mark>
        {after}
      </blockquote>
      <figcaption>Complaint {id}</figcaption>
    </figure>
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

export function DraftView({ draft, number }: { draft: Draft; number: number }) {
  const { case: found, complaints, recalls, set_aside, run, recorded } = draft;
  const aside = Object.entries(set_aside);
  return (
    <section className="draft">
      <h3>Draft {number} by the agents</h3>
      {recorded && (
        <p className="recorded">
          This is a recording of a real investigation from {day(recorded.on)}. {recorded.note}
        </p>
      )}
      <p className="failure">{found.failure}</p>

      <h4>What drivers wrote</h4>
      {found.evidence.map((quote) => (
        <Complaint
          key={quote.complaint_id + quote.words}
          id={quote.complaint_id}
          text={complaints[quote.complaint_id]}
          quote={quote.words}
        />
      ))}

      <h4>Past recalls</h4>
      {found.recalls.length ? (
        <ul className="recalls">
          {found.recalls.map(({ campaign, same_failure }) => (
            <Recall key={campaign} campaign={campaign} same={same_failure} recall={recalls[campaign]} />
          ))}
        </ul>
      ) : (
        <p>None of those found describes the same failure.</p>
      )}

      <h4>What speaks against a safety defect</h4>
      {found.doubts.length ? (
        <ul>
          {found.doubts.map((doubt) => (
            <li key={doubt.reason}>
              {doubt.reason[0].toUpperCase() + doubt.reason.slice(1)}
              <span className="quiet"> (complaints {doubt.complaints.join(", ")})</span>
            </li>
          ))}
        </ul>
      ) : (
        <p>Nothing in the complaints that were read.</p>
      )}

      {aside.length > 0 && (
        <>
          <h4>Set aside: these texts give orders to the reader</h4>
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
