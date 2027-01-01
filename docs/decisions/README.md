# Decisions

Each record says why we chose as we did. Most also say what else was possible, what the choice costs, and when we would choose differently. Wherever we could, we measured first.

**If you have ten minutes, begin with these five:**

- [Judge by replaying the past](0007-judge-by-replaying-the-past.md): how to test a system whose answers come a year later
- [Fixed steps, one model, and no verdict](0017-fixed-steps-and-no-verdict.md): we also built a single agent and a team of agents, and measured all three
- [Two models must agree](0026-two-models-must-agree-on-a-recall.md): a mistake that every test had missed
- [A second final test](0028-a-second-final-test.md): the plan was written first, and the result was not the one we hoped for
- [New signals stay out](0029-signals-that-did-not-help.md): seven good ideas that did not help

## Data

| | Decision | Why |
| --- | --- | --- |
| 3 | [Keep every original file](0003-keep-every-original-file.md) | The agency replaces its files every day, and the version of yesterday is gone |
| 4 | [Databricks does the data work, once a week](0004-databricks-does-the-data-work.md) | It is free without an end date. For the size alone, PostgreSQL would be enough |
| 5 | [Load raw lines, then update by key](0005-load-raw-then-update-by-key.md) | A mistake in our cleaning code can be repaired and run again |
| 6 | [One name for each vehicle part](0006-one-name-for-each-part.md) | Drivers and makers use different names, and no error shows it. Now 22% more recalls find their complaints |

## Warnings

| | Decision | Why |
| --- | --- | --- |
| 7 | [Judge the warnings by replaying the past](0007-judge-by-replaying-the-past.md) | Only 3 in 100 vehicle parts are recalled within a year, so a system that never warns would be 97% accurate |
| 8 | [A simple weighted model gives the warnings](0008-simple-model-for-warnings.md) | Decision trees were not better. There are only a few hundred recalls to learn from |
| 9 | [A word model reads the complaints](0009-word-model-reads-complaints.md) | With the same examples, it was right more often than a small language model, and it is hundreds of times faster |
| 10 | [A new model must be as good as the old one](0010-approve-models-by-measurement.md) | A model can get worse without any error |
| 27 | [One warning covers the neighbouring model years](0027-one-warning-for-neighbouring-years.md) | Nobody opens five cases for one engine. The same 20 places now catch 16% of the recalls instead of 14% |
| 28 | [A second final test, planned before it runs](0028-a-second-final-test.md) | The first one could not tell our model from a formula with one line |
| 29 | [New signals stay out of the ranking](0029-signals-that-did-not-help.md) | We tried seven, and none found clearly more recalls |
| 34 | [A test that everybody can watch](0034-a-test-that-everybody-can-watch.md) | Nobody can spoil a list that is older than the recalls |
| 36 | [A simpler model waits for its test](0036-a-simpler-model-waits-for-its-test.md) | It looked better, but it was the best of five ideas |

## Search for past recalls

| | Decision | Why |
| --- | --- | --- |
| 11 | [Search by meaning only where the question needs it](0011-search-only-what-needs-meaning.md) | SQL finds every complaint about the brakes of one car. A search by meaning would silently leave some out |
| 12 | [Test the search with real questions](0012-real-questions-with-known-answers.md) | Invented questions borrow the words of the answer, so every search looks better than it is |
| 13 | [Run our own small embedding model](0013-run-our-own-embedding-model.md) | The free hosted one reads one text a second. Ours was as good as models that are much slower |
| 14 | [Filter by vehicle, rewrite the question, then search both ways](0014-filter-rewrite-then-search-both-ways.md) | The filter does most of the work, and re-ranking did not help |

## Agents

| | Decision | Why |
| --- | --- | --- |
| 15 | [Test the agents only on recalls they cannot know](0015-test-agents-on-what-they-cannot-know.md) | A language model does not foresee an old recall. It remembers it |
| 16 | [One MCP server for all evidence, and hidden arguments](0016-one-server-for-all-evidence.md) | The model cannot change what it does not see, such as the vehicle and the day |
| 17 | [Fixed steps, one model, and no verdict](0017-fixed-steps-and-no-verdict.md) | A team of agents needed twice as many calls and found nothing more |
| 18 | [Assume the model obeys the wrong person](0018-assume-the-model-obeys-the-wrong-person.md) | Without protection, 27 of 160 planted instructions worked. With all protections, none did |
| 19 | [Agents draft, people decide, and the database remembers](0019-agents-draft-people-decide.md) | "The AI said so" is no answer when somebody asks months later |
| 24 | [No change of the agents without a measurement](0024-no-change-of-the-agents-without-a-measurement.md) | One sentence less in a prompt breaks no test, and it can halve the quality |
| 26 | [Two models must agree before we write "same failure"](0026-two-models-must-agree-on-a-recall.md) | 17 of 43 such labels were wrong. In our trial, it was 4% afterwards |
| 32 | [Every claim and every doubt needs a source](0032-every-claim-needs-a-source.md) | Every quote was true, but more than one draft in four said something that stood in none of the quoted complaints |

## Product

| | Decision | Why |
| --- | --- | --- |
| 1 | [Two backends](0001-two-backends.md) | The agents have no way to change a case, and a stuck agent blocks nobody |
| 2 | [Readiness checks include the database](0002-readiness-includes-the-database.md) | To start a service again does not repair its database |
| 20 | [Show the steps as they happen](0020-show-the-steps-as-they-happen.md) | A page that only shows a turning wheel looks broken |
| 21 | [One set of tables for any PostgreSQL](0021-one-schema-for-any-postgresql.md) | The demonstration needs no network, and the same tables worked in Lakebase |
| 23 | [Sessions live in the database](0023-sessions-in-the-database.md) | With two copies of a service, each release would sign everybody out |
| 30 | [The public demonstration has no server](0030-a-demo-without-a-server.md) | We found no place that runs four services for free, for good and without a credit card |

## Operations

| | Decision | Why |
| --- | --- | --- |
| 22 | [A release that can go back by itself](0022-a-release-that-can-go-back.md) | Kubernetes stops a bad release, but it does not go back |
| 25 | [One open standard for monitoring](0025-one-open-standard-for-monitoring.md) | With another product, only one address changes |
| 31 | [Every push looks for known holes](0031-look-for-known-holes.md) | When we looked for the first time, all four images had some |
| 33 | [A backup counts only after it was used](0033-a-backup-that-was-used.md) | On every push, a program deletes the database and brings it back |
| 35 | [A limit at the door, and no automatic scaling](0035-a-limit-at-the-door.md) | 1,000 people were no problem. One stranger who guessed passwords was |
