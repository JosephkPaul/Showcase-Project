# Stage 6: from a warning to a decision

This guide explains the part that people see: how a warning becomes a case, how the agents work in front of your eyes, and how a person decides. It ends with interview questions and model answers.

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

The same part of the same vehicle is always one case, no matter how many months it stays on the list. Only its numbers change.

## 2. What the page shows, and why

- **Every quote is marked in the full text.** The reader sees at once what the driver wrote before and after it. A quote without its surroundings can mislead, even when it is exact.
- **Doubts stand next to the evidence.** The page asks for a decision, and it does not push towards one.
- **Texts that were set aside are shown.** If the guard made a mistake, only a person can notice it.
- **There is no percentage.** We tested the model's "chance of a recall", and it was no better than a coin toss ([decision 17](decisions/0017-fixed-steps-and-no-verdict.md)).
- **A recording says that it is one.** The mark is stored in the draft, so it can never be mistaken for a live result.

## 3. The demonstration needs no account

`docker compose up --build` starts everything with two things on board:

- the first 20 real warnings of November 2026
- eight investigations that really ran on December 30, 2026, each with its steps and its real pauses, shown at double speed

In one of the eight, the Honda Pilot, we planted an instruction in a complaint ourselves. The page says so. You can watch how the guard finds it.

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

**A true quote can support a wrong sentence.** In the recording of the Honda Pilot, every quote is exact: drivers hear a clicking noise when they turn the wheel. But the draft says that the failure may cause "loss of steering control". Nobody wrote that. Our code checks the quotes and not the sentence above them. This is why the page puts the full texts under the sentence, and why a person decides.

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

1. Open the **2026 Honda Odyssey, engine**, and click **Let the agents investigate**. Explain the steps while they appear.
2. Show a marked quote, then the past recall of another maker with the same failure.
3. Write a reason and click **Open an investigation**. Show the new line in the audit trail.
4. Open the **2026 Honda Pilot, steering**, and let the agents investigate. Scroll to the text that was set aside, and tell the story of the attack.
5. Ask your listeners whether the sentence at the top follows from the quotes. It does not quite, and that is why a person decides.

Only eight cases have a recording: places 1, 2, 3, 4, 6, 8, 9 and 10. To start again with an empty trail: `docker compose down --volumes`.

### With the real models

This needs a sign-in to Databricks. Type the first three lines of "The service" in the [stage 5 guide](stage-5-agents.md#7-run-it-yourself), and then:

```
$env:RECORDINGS = "off"
docker compose --profile live up --build
```

Now every case can be investigated. We tested the two halves separately: the investigations with the real models inside Databricks, and the page with recordings. In an interview, use the recordings. They need no network, and they are real results.

### With PostgreSQL inside Databricks

Databricks has its own PostgreSQL, called Lakebase. `databricks bundle deploy` creates one from [lakebase.yml](../data/resources/lakebase.yml), together with a copy of the monthly list. We ran our two migration files there on December 30, 2026, without changing a letter. Then we ran the statement that turns warnings into cases: 200 warnings became 200 cases. The search by meaning worked, and the trail refused a change with "events can only grow".

The case service itself still uses the local database. To connect it, somebody has to create a database account in Databricks, and the page would not work without a network any more. [Decision 21](decisions/0021-one-schema-for-any-postgresql.md) has the reasons and the steps.

## 8. Interview questions and model answers

**Show me what you built.**
This page lists the parts of vehicles that my model finds most suspicious this month. I open one and let the agents investigate. You see each step as it happens. The result is a draft: one sentence with the failure, quotes marked in the full complaints, past recalls, and what speaks against a defect. The agents cannot decide anything. I read, give a reason and decide, and the audit trail keeps it.

**Why may the agents not close a case that is clearly harmless?**
Because the texts they read come from strangers, and a planted sentence could make a dangerous case look harmless. So the agents have no right to decide, not in the prompt but in the service. The answer to such a request is "403, forbidden". I also gain something in court: every decision has a name and a reason.

**What happens if two people decide at the same moment?**
Each decision names the draft it is about, and the database changes the case only if that draft is still the newest and nobody has decided. The second person gets "conflict", and the page asks them to read again. That is an optimistic lock. A real lock would make people wait for somebody who went to lunch.

**How do you make an audit trail that people can trust?**
There is no update and no delete, only new lines. I put this rule into the database as a trigger, because a rule in Java holds only for Java. A test tries to change a line and expects an error. The owner of the database can still switch the trigger off. If I had to stop that too, I would add checksums that depend on each other, or copy the trail to a storage that cannot be changed.

**Why server-sent events and not WebSockets?**
Only the server has news, and server-sent events are a normal HTTP answer that stays open. That works with nginx, cookies and logs as usual. I do not use the browser's `EventSource`, because it can only send GET and calls again by itself. My call starts work and saves a draft, so it must be a POST, and it must not repeat by itself.

**What was hard about streaming through a proxy?**
nginx collects an answer before it passes it on. Everything worked, but all steps would arrive at once at the end. I switched buffering off for this one address. The browser test on GitHub looks at the page while an investigation runs.

**Where do you store the vectors, and why not in a vector database?**
In PostgreSQL with pgvector, next to the cases. A similar case is only useful if it has been decided, so the search needs the status, and one SQL statement does both. With some thousand cases an exact comparison takes milliseconds. A second database would mean two copies to keep equal. For my 13,865 recalls I use the search of Databricks, because the texts live there and I need keywords and meaning together.

**What is Lakebase, and why would you use it?**
It is PostgreSQL that runs inside Databricks. The interesting part is the copy: a table from the lakehouse appears in PostgreSQL by itself, so no program has to move my warnings every month. I ran my tables there without changing them. For the demonstration I keep a local PostgreSQL, because it starts with one command and without an account. One detail surprised me: a list of texts arrives as JSON, so I stored it as JSON in both places.

**How did you choose the border for "similar"?**
I measured it. My tests had left 852 drafts, and some were about the same warning, written in different words. So I had pairs that should be similar, without labelling anything. At 0.88, 72% of these pairs count as similar, but only 0.4% of the pairs about different parts. My first guess of 0.80 let 14% of the wrong pairs in.

**Why two languages?**
The agents need Python, because the libraries are there. The cases need firm transactions, roles and a schema that grows in steps, and Spring Boot is strong at that. The border between them is also a border of rights: the agents have to knock at the door like everybody else. For a small team without such rules, I would write one service.

**How do you test all this together?**
In layers. The rules of the cases run against a real PostgreSQL in a container, not against an imitation. The agent service is tested with a fake model that gives fixed answers. The page is tested with fake answers of the services. And on every push, GitHub starts the whole system, and a real browser signs in, investigates, decides and signs out.

**What is missing for real use?**
Three things. The sign-in must come from the company, with OpenID Connect, instead of one fixed account. An investigation should survive a restart, so it belongs into a queue. And somebody must look at how people use the drafts. If they always click "open" after ten seconds, the human check is only decoration.
