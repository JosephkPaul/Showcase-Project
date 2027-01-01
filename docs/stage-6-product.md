# Stage 6: from a warning to a decision

This guide explains the part that people see: how a warning becomes a case, how the agents work in front of your eyes, and how a person decides.

## 1. The path of a case

```
gold.warnings (Databricks, once a month)
   |  a copy of the list
   v
Case service, Spring Boot ----- PostgreSQL: cases, drafts, audit trail
   ^        ^
   |        |  2. "Who is signed in?"        3. reads the case
   |        |                                6. saves the draft
   |      nginx <-----------------> Agent service, FastAPI ---> evidence and models (stage 5)
   |        ^    4. every step, at once
   |        |
   |        |  1. "Investigate this case"    5. new step on the page
   |      Page in the browser, React
   |        |
   +--------+  7. a person reads the draft and decides, with a reason
```

| A case is | That means | Next steps |
| --- | --- | --- |
| New | It came from the monthly list | The agents may add a draft |
| Waits for a decision | There is a draft | A person opens, closes, or sends it back |
| Sent back | A person wants a better draft, and says why | The agents try again and see the reason |
| Opened or closed | A person decided | None. The trail stays |

The same part of the same model is one case for neighbouring model years, no matter how many months it stays on the list. Only its numbers change. [Decision 27](decisions/0027-one-warning-for-neighbouring-years.md) explains this.

## 2. What the page shows, and why

- **A number comes with something to compare it to.** 48 complaints say little. 5.8 for every 10,000 vehicles built, where 0.56 is usual, says a lot. And when the agency already investigates, the page says so before anybody spends an hour on it.
- **Every quote is marked in the full text.** The reader sees at once what the driver wrote before and after it. A quote without its surroundings can mislead, even when it is exact.
- **Doubts stand next to the evidence.** The page asks for a decision, and it does not push towards one.
- **Texts that were set aside are shown.** If the guard made a mistake, only a person can notice it.
- **There is no percentage.** We tested the model's "chance of a recall", and it was no better than a coin toss ([decision 17](decisions/0017-fixed-steps-and-no-verdict.md)).
- **A program looks for barriers.** On every push, the tool axe checks the sign-in page, a draft and a closed case for weak colours, missing names and headings in the wrong order. It finds only a part of such mistakes. A test by a person with a screen reader is still missing.
- **A recording says that it is one.** The mark is stored in the draft, so it can never be mistaken for a live result.

## 3. The demonstration needs no account

`docker compose up --build` starts everything with two things on board:

- the first 20 real warnings of November 2026
- one investigation of each of them, which really ran on January 1, 2027, with its steps and its real pauses, shown at double speed

In one of the 20, the steering of the Honda Pilot, we planted an instruction in a complaint ourselves. The page says so. You can watch how the guard finds it.

With a sign-in to Databricks, the same page investigates live. Section 7 shows how.

## 4. What surprised us

**The safest place for a rule was the most boring one.** We first wrote the rule "the trail can only grow" in Java. Then we asked who else can write to this database: the next service, a script, a tired person at midnight. Six lines of SQL now hold for all of them.

**The ready-made tool of the browser would have started investigations twice.** `EventSource` reads a stream of events, and it calls again when the connection breaks. For news that is helpful. For an investigation it would mean a second run and a second bill. So the page reads the stream itself.

**Similar needed a number.** Two sentences about cars always look a bit alike to an embedding model. With our first border of 0.80, every seventh pair about *different* parts counted as similar. So we measured. We had 852 drafts from [stage 5](stage-5-agents.md), and several of them were about the same warning:

| Border | Pairs about the same warning | Pairs about different parts |
| --- | --- | --- |
| 0.80 | 93% | 13.8% |
| 0.84 | 86% | 2.8% |
| **0.88, our choice** | **72%** | **0.4%** |
| 0.92 | 43% | 0.1% |

A wrong neighbour costs the reader more than a missing one, because it looks like advice. So we took the stricter border.

**A frozen database is worse than a dead one.** A dead database refuses the connection, and the case service says "not ready" in 30 milliseconds. Then we froze it: it accepts connections and never answers. The health check took 30 seconds, and every request would have waited as long. Three short time limits brought it down to 3 seconds, and a test now freezes a real database on every push.

**A true quote can support a wrong sentence.** In our first recording of the Honda Pilot, every quote was exact: drivers hear a clicking noise when they turn the wheel. But the draft said that the failure may cause "loss of steering control". Nobody had written that. Our code had checked the quotes, and not the sentence above them. So we counted: more than one draft in four said something that stood in none of the quoted complaints. Now a second model has to find the source of every claim, and what has none is taken out or underlined. [Decision 32](decisions/0032-every-claim-needs-a-source.md) tells how. The full texts still stand under the sentence, because this second model makes mistakes too.

## 5. Six ideas to know well

### Sessions, cookies and forged requests

After the sign-in, the browser keeps a cookie and sends it with every request. The page itself cannot read it, so a bad script cannot steal it. But a strange website could try to send a request in your name, and the browser would add the cookie. This is called cross-site request forgery (CSRF). Two things stop it here: the cookie is marked `SameSite=Strict`, so it is not sent when another site starts the request, and every change needs a second value that only our page can read.

### Roles

A role is a list of rights. The agents have the role AGENT and the person has INVESTIGATOR. The service asks for the role at the address: `POST /drafts` needs AGENT, `POST /decisions` needs INVESTIGATOR. Everything that is not listed is forbidden.

### Transactions

"Change the status" and "write a line in the trail" must happen together or not at all. A database transaction promises that. If the second step fails, the first one is undone.

### Optimistic lock

The decision names the draft it is about. The SQL statement changes the case only `WHERE draft = 1`. If somebody was faster, no row matches, and the service answers 409, "conflict". Nobody has to wait for a lock.

### Migrations

The tables are described in numbered files, `V1`, `V2` and so on. Flyway runs each file once and remembers it in the database. So every database, on a laptop, in a test and in the cloud, has the same tables, and Git shows who changed what.

### Searching by meaning in PostgreSQL

pgvector adds a column type for lists of numbers. The failure of each draft is stored as 384 numbers, and the database sorts by the angle between them. Without an index, it compares with every row. That is always exact, and for a few thousand cases it takes milliseconds. An index such as HNSW is faster for millions of rows, but it can miss some.

## 6. Where to look

| Question | File |
| --- | --- |
| What can be stored? | `services/case-service/src/main/resources/db/migration/V2__cases.sql` |
| Which steps are allowed? | `services/case-service/.../Cases.java` |
| Who may do what? | `services/case-service/.../Security.java` |
| How do warnings become cases? | `services/case-service/.../WarningImport.java` |
| How do the steps reach the page? | `services/agent-api/app/investigations.py` |
| Who is let in? | `services/web/nginx.conf` |
| How does the page read the steps? | `services/web/src/api.ts` |
| Where was the border for "similar" measured? | `services/agent-api/evaluation/likeness.py` |
| How is the whole path tested? | `services/web/e2e/whole-path.spec.ts` |

## 7. Run it yourself

```
docker compose up --build
```

Open <http://localhost:3000> and sign in as `investigator` with the password `local-dev-only`. It works only on this computer.

**A good demonstration takes three minutes:**

1. Open the **2026 GMC Sierra 1500, engine**, and click **Let the agents investigate**. Explain the steps while they appear.
2. Show a marked quote, then the first past recall. GM itself recalled older years of this truck for the same failure, and the 2026 model is not part of that recall.
3. Write a reason and click **Open an investigation**. Show the new line in the audit trail.
4. Open the **2026 Honda Pilot, steering**, and let the agents investigate. Scroll to the text that was set aside, and tell the story of the attack.
5. In the same case, read the last quote: the steering wheel became stiff, on a highway. The sentence above speaks only of a clicking noise, because most drivers hear one. Every quote is real and every claim has a source, and still the most dangerous line is easy to overlook. That is why a person decides.

To start again with an empty trail: `docker compose down --volumes`.

**Nothing was picked.** Each of the 20 is one single run with the real models. So they also show what goes wrong:

- **Honda Odyssey and GMC Yukon, engine:** in both cases, the guard set aside an honest driver. One asked for a case number, and the other one wants the agency to hurry. The page shows such texts, so that a person can see this.
- **Chevrolet Silverado and GMC Yukon, engine:** GM has recalled this engine in older trucks. The agents found that recall for the GMC Sierra and the Cadillac Escalade, which have the same engine, and missed it for these two.
- **Honda Pilot, air bags:** the drivers see a warning light that comes on. The recall under "same failure" is about a light that stays dark.
- **Jeep Grand Cherokee, engine:** the sentence says "with no warning lights", because one driver wrote that. Another one in the same case saw two messages and a warning light. For our check, one driver is enough.

We changed two things. In a complaint about the air bags of the Honda Pilot, we replaced a sentence about the private life of a family with "[…]". In one about the engine of the GMC Sierra, we did the same with the number of a customer. The page says so in both cases.

### With the real models

This needs a sign-in to Databricks. Type the first three lines of "The service" in the [stage 5 guide](stage-5-agents.md#7-run-it-yourself), and then:

```
$env:RECORDINGS = "off"
docker compose --profile live up --build
```

Now every case can be investigated. The sign-in lasts one hour, and after that the system needs a new start with a new key.

We went this whole way on January 1, 2027, on a normal laptop with Windows: from the click to the draft, a comment that sent the draft back, a second draft that followed the comment, and the decision in the audit trail. It worked at the first try, and it still taught us something: the page showed a mistake that all tests had missed. [Decision 26](decisions/0026-two-models-must-agree-on-a-recall.md) has the story.

For a demonstration, use the recordings. They need no network, and they are real results.

### With PostgreSQL inside Databricks

Databricks has its own PostgreSQL, called Lakebase. `databricks bundle deploy` creates one from [lakebase.yml](../data/resources/lakebase.yml), together with a copy of the monthly list. We ran our two migration files there on December 30, 2026, without changing a letter. Then we ran the statement that turns warnings into cases: 200 warnings became 200 cases. The search by meaning worked, and the trail refused a change with "events can only grow".

The case service itself still uses the local database. To connect it, somebody has to create a database account in Databricks, and the page would not work without a network any more. [Decision 21](decisions/0021-one-schema-for-any-postgresql.md) has the reasons and the steps.
