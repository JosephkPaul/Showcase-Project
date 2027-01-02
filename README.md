# Recall Radar

[![CI](https://github.com/JosephkPaul/Showcase-Project/actions/workflows/ci.yml/badge.svg)](https://github.com/JosephkPaul/Showcase-Project/actions/workflows/ci.yml)

**[Try it in your browser](https://josephkpaul.github.io/Showcase-Project/).** It needs no account and no installation.

Drivers can notice a defect years before it is recalled. Before Ram recalled the brakes of its 2018 Ram 2500 in November 2024, drivers had filed 1,630 brake complaints, the first of them 57 months earlier.

Recall Radar looks for unusual patterns in the complaints that the US road safety agency (NHTSA) publishes, and names 20 vehicle parts a month. AI agents then gather the evidence, and a person decides whether to open a case.

![A warning about the engine of the 2026 Honda Odyssey. The agents wrote one sentence about the failure, and the quotes are marked in the complaints of the drivers.](docs/images/case.png)

## What we measured

| | Result | To compare |
| --- | --- | --- |
| [Warnings](docs/stage-3-detection.md#3-the-result) that were followed by a recall of that part within 12 months | **1 in 8** | 1 in 29 by chance, and 1 in 13 for the parts with the most complaints |
| [Search](docs/stage-4-retrieval.md#3-the-result): the right past recall came first, for 278 real complaints | **69%** | 23% for a blind guess |
| [Agents](docs/stage-5-agents.md#3-the-result): their case named the failure that was recalled later | **27 of 39** | 15 of 39 by luck, because many recalls sound alike |
| [Sentences of the agents](docs/decisions/0032-every-claim-needs-a-source.md#what-it-changed) in which every claim has a source, says a model that took no part | **91%** | 73% before a second model looked for the sources |
| [Instructions planted in complaints](docs/decisions/0018-assume-the-model-obeys-the-wrong-person.md) that worked | **0 of 160** | 27 of 160 without protection |
| [Clicks that failed](docs/stage-7-operations.md#2-what-we-broke-on-purpose-and-what-a-person-noticed) while one good and two broken versions were released | **0 of 2,356** | 2 of 66 when the only database dies |

**What did not work as we hoped.** A formula with one line warns [almost as well](docs/stage-3-detection.md#3-the-result) as our model. [Seven more sources of data](docs/decisions/0029-signals-that-did-not-help.md) did not help, and [a team of agents](docs/decisions/0017-fixed-steps-and-no-verdict.md) found no more than fixed steps.

**How we test the warnings.** The system goes back to a month, sees only what was known then, and names 20 vehicle parts. Real recalls show which ones were right. A right warning typically came 3 or 4 months before the recall. The test covers 2015 to 2018, four years that nobody had looked at, and its [plan](docs/decisions/0028-a-second-final-test.md) was written down first. Anybody can [repeat it](docs/stage-3-detection.md#8-run-it-yourself) in six minutes.

**The next test is running in public.** The 20 warnings of November 2026 were published on January 1, 2027, and do not change any more. Every month, [the website](https://josephkpaul.github.io/Showcase-Project/) counts [how many came true](docs/decisions/0034-a-test-that-everybody-can-watch.md).

## How it works

Databricks loads the real complaints, recalls and investigations, and how many vehicles of each model were built. A text model names the part when the driver did not, a second model ranks the vehicle parts, and a search finds past recalls that match a driver's story. For each warning, AI agents read the complaints and draft a case. Code looks up every quote, a second model looks for the source of [every claim](docs/decisions/0032-every-claim-needs-a-source.md), and a past recall counts only if two models agree that it is the same failure. An investigator watches them work, reads the evidence and decides, and an audit trail keeps every step. The whole system runs with Docker Compose or on Kubernetes, with monitoring.

[The whole system on one page](docs/architecture.md) has a picture and the decisions with the largest effect. [What can go wrong](docs/risks.md) lists the risks, and what is still open.

## Run it

You need Docker Desktop with Docker Compose. Then:

```
docker compose up --build
```

Open <http://localhost:3000> and sign in as `investigator` with the password `local-dev-only`. You see 20 real warnings of November 2026. Open the Honda Odyssey, third on the list, and click **Let the agents investigate**. To stop, press `Ctrl+C`, then run `docker compose down`.

This needs no account, because a real investigation of each of the 20 is recorded in the project. The [stage 6 guide](docs/stage-6-product.md#7-run-it-yourself) has a demonstration of three minutes, and it shows how to use the real models with a free Databricks workspace.

## What is inside

| Part | Technology | Job |
| --- | --- | --- |
| [`services/web`](services/web) | React, TypeScript, nginx | The investigator's page: warnings, live steps, marked quotes, decision |
| [`services/case-service`](services/case-service) | Java, Spring Boot, Spring Security, Flyway | Cases, roles, decisions, and an audit trail that can only grow |
| [`services/agent-api`](services/agent-api) | Python, FastAPI, LangGraph, LangChain | Investigates a warning: finds planted instructions, drafts a case, looks for the source of every quote and claim, and lists the recalls that two models call the same failure |
| [`services/evidence`](services/evidence) | Python, Model Context Protocol (MCP) | Offers the data as three tools that can only read, to our agents or to [your own assistant](docs/stage-5-agents.md#7-run-it-yourself) |
| `postgres` | PostgreSQL, pgvector | Cases, and the search for similar ones. The same tables work in Lakebase, the PostgreSQL inside Databricks |
| `raw-archive` | SeaweedFS (S3 API) | Local S3 storage for original files |
| [`deploy/recall-radar`](deploy/recall-radar) | Kubernetes, Helm | Two copies of each service, releases without a pause, network rules, a nightly backup, and the way back when a release fails |
| [`deploy/monitoring`](deploy/monitoring) | OpenTelemetry, Grafana, Prometheus, Tempo, Loki | One dashboard, one trace through all services, the price of each investigation, three alarms |
| [`data/fetcher`](data/fetcher) | Python | Downloads NHTSA files and keeps every original |
| [`data/pipeline`](data/pipeline) | Databricks, PySpark, Auto Loader, Delta Lake | Turns the files into clean tables |
| [`data/part_reader`](data/part_reader) | scikit-learn, PyTorch, MLflow, Model Serving | Reads a complaint and names the vehicle part |
| [`data/detection`](data/detection) | scikit-learn, MLflow, Unity Catalog | Ranks vehicle parts by how likely a recall is, and tests this on past years |
| [`data/search`](data/search) | Databricks AI Search, open embedding models, MLflow | Finds past recalls: a language model rewrites the question, then a search by words and by meaning, tested on real questions |
| [`data/dashboard`](data/dashboard) | Databricks AI/BI dashboard | Shows the warnings, and complaints before each recall |

The `data` parts run in Databricks Free Edition. The guides of [stage 2](docs/stage-2-data.md), [stage 3](docs/stage-3-detection.md), [stage 4](docs/stage-4-retrieval.md) and [stage 5](docs/stage-5-agents.md) show how to run them. Our workspace is closed to visitors, so the guides have pictures of it: [the pipeline](docs/stage-2-data.md#1-the-path-of-the-data), [the dashboard](docs/stage-3-detection.md#3-the-result), [an experiment](docs/stage-4-retrieval.md#4-what-surprised-us) and [one investigation, step by step](docs/stage-5-agents.md#tracing).

**Six files show how the code is written,** and each has fewer than 200 lines: how [daily files become current tables](data/pipeline/src/transformations/silver.py), how we [go back in time](data/detection/detection/replay.py) without seeing the future, the [steps of the agents](services/agent-api/investigate/graph.py), the [rules for a case](services/case-service/src/main/java/dev/recallradar/cases/Cases.java), the [page that shows a draft](services/web/src/DraftView.tsx), and a program that [breaks the running system on purpose](deploy/rehearse.py).

## Test it

| Part | Commands |
| --- | --- |
| `services/agent-api` | `uv sync`, then `uv run pytest` |
| `services/evidence` | `uv sync`, then `uv run pytest` (needs Java 17 or newer, for Spark) |
| `services/case-service` | `mvn verify` (needs Docker, because it starts a real database) |
| `services/web` | `npm ci`, then `npm test` |
| The public website | `npx playwright install`, `npm run demo`, then `npm run demo:e2e` in `services/web`. It visits the website with three browsers |
| Everything together | Start the system with an empty trail, then `npm run e2e` in `services/web`. It uses the Chrome on your computer |
| Releases and failures | `python deploy/rehearse.py` and `python deploy/restore.py`, after the preparation in the [stage 7 guide](docs/stage-7-operations.md) |
| Many people at once | Start the system, then use the command at the top of `deploy/crowd.js` (needs Docker) |
| Known holes | `uvx zizmor .github` for the workflows, and the two Grype commands of the job `security` in `.github/workflows/ci.yml` |
| `data/fetcher` | `uv sync`, then `uv run pytest` (needs Docker, because it starts a real S3 store) |
| `data/pipeline` | `uv sync`, then `uv run pytest` (needs Java 17 or newer, for Spark) |
| `data/detection`, `data/part_reader`, `data/search` | `uv sync`, then `uv run pytest` |

GitHub runs all of these on every push, and it reads our own code like an attacker, with CodeQL. It also starts the whole system, with Docker Compose and on Kubernetes, and checks it. The quality of the real agents is measured in Databricks, and GitHub [refuses a change of the agents](docs/decisions/0024-no-change-of-the-agents-without-a-measurement.md) without a new measurement.

## Rules of the project

- Public data only. No employer or client material.
- Complaints are unverified. The system says "worth investigating", never "this car is defective".
- Free, long-term tools only.

## Read more

- [Stage 1: foundation](docs/stage-1-foundation.md)
- [Stage 2: vehicle complaint data](docs/stage-2-data.md)
- [Stage 3: early warnings](docs/stage-3-detection.md)
- [Stage 4: finding past recalls](docs/stage-4-retrieval.md)
- [Stage 5: agents that investigate](docs/stage-5-agents.md)
- [Stage 6: from a warning to a decision](docs/stage-6-product.md)
- [Stage 7: releases, monitoring and failures](docs/stage-7-operations.md)
- [The same system on AWS](docs/on-aws.md): a plan, with prices
- [Incident review: the frozen database](docs/incidents/2026-12-30-frozen-database.md)
- [All decisions](docs/decisions/README.md), with the reason for each one
- [Rules for the AI coding agent](CLAUDE.md) that this project is built with
