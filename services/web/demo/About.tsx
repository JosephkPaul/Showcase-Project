const CODE = "https://github.com/JosephkPaul/Showcase-Project";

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
