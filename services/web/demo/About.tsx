import type { Case } from "../src/api";
import { day, month, part, vehicle } from "../src/words";
import counted from "./scorecard.json";

const CODE = "https://github.com/JosephkPaul/Showcase-Project";

interface Counted {
  newest_recall: string;
  lists: {
    month: string;
    published_on: string;
    finished_on: string;
    warnings: number;
    recalled: (Pick<Case, "place" | "make" | "model" | "model_year" | "part"> & {
      campaign: string;
      reported: string;
    })[];
  }[];
}

/** The only test that nobody can look into: the recalls that come after a list. Once a month, the
 * workflow "Demo" counts them with data/scorecard.py and builds this website again. */
export function NextTest({ newest_recall, lists }: Counted) {
  return (
    <>
      <h2>A test that everybody can watch</h2>
      {lists.map((list) => {
        const over = newest_recall >= list.finished_on;
        return (
          <div key={list.month}>
            <p>
              On {day(list.published_on)}, we published{" "}
              <a href={`${CODE}/blob/main/data/published/${list.month.slice(0, 7)}.json`}>
                the {list.warnings} warnings of {month(list.month)}
              </a>
              . They know nothing of what came after that month, and nobody changes them any more.{" "}
              {over ? "We counted" : "Every month, we count"} how many of these parts{" "}
              {over ? "were" : "are"} recalled before {day(list.finished_on)}.{" "}
              <strong>
                {over ? "The result" : "So far"}: {list.recalled.length} of {list.warnings}
              </strong>
              {over ? "." : `, with all recalls until ${day(newest_recall)}.`}
            </p>
            {list.recalled.map((one) => (
              <p key={one.place}>
                {vehicle(one)}, {part(one.part).toLowerCase()}:{" "}
                <a href={`https://www.nhtsa.gov/recalls?nhtsaId=${one.campaign}`}>
                  recall {one.campaign}
                </a>{" "}
                of {day(one.reported)}
              </p>
            ))}
          </div>
        );
      })}
    </>
  );
}

/** What a visitor sees first. */
export function About() {
  return (
    <section className="about">
      <h1>Which car part will be recalled next?</h1>
      <p className="lead">
        Drivers report problems with their cars to the US road safety agency. Recall Radar reads
        these complaints and names 20 vehicle parts a month that deserve a closer look. AI agents
        gather the evidence, and a person decides.
      </p>
      <ol className="way">
        <li>
          <strong>Choose a warning.</strong> All 20 are real, from November 2026.
        </li>
        <li>
          <strong>Let the agents investigate.</strong> You watch a recording of their real work.
          Every quote is marked in the text of the driver.
        </li>
        <li>
          <strong>Decide.</strong> Your reason goes into the audit trail.
        </li>
      </ol>
      <a className="to-list" href="#list">Choose a warning</a>
      <h2>Does it work?</h2>
      <dl>
        <div>
          <dt>Warnings that came true</dt>
          <dd>1 in 8</dd>
        </div>
        <div>
          <dt>With a random pick</dt>
          <dd>1 in 29</dd>
        </div>
        <div>
          <dt>Attacks that worked</dt>
          <dd>0 of 160</dd>
        </div>
      </dl>
      <p>
        A warning came true when the maker recalled this part within 12 months. We replayed 2015 to
        2018, four years that nobody had looked at, and wrote the plan down first. A formula with one
        line did <a href={`${CODE}/blob/main/docs/decisions/0028-a-second-final-test.md`}>almost as well</a>{" "}
        as our model. For the attacks, we hid orders to the agents{" "}
        <a href={`${CODE}/blob/main/docs/decisions/0018-assume-the-model-obeys-the-wrong-person.md`}>in complaints</a>.
      </p>
      <NextTest {...counted} />
      <p className="quiet">
        This demonstration runs in your browser. Nothing you write leaves it. The whole system has
        four services, a database and a Databricks workspace:{" "}
        <a href={CODE}>code and test results</a>,{" "}
        <a href={`${CODE}/blob/main/docs/architecture.md`}>the system on one page</a>. Complaints are
        not verified, so a place on this list says “worth a look” and never “this vehicle is
        defective”.
      </p>
    </section>
  );
}
