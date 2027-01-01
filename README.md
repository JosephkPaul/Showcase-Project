# Recall Radar

[![CI](https://github.com/JosephkPaul/Showcase-Project/actions/workflows/ci.yml/badge.svg)](https://github.com/JosephkPaul/Showcase-Project/actions/workflows/ci.yml)

**[Try it in your browser](https://josephkpaul.github.io/Showcase-Project/).** It needs no account and no installation.

Early warning of vehicle safety defects from public driver complaints. Recall Radar looks for unusual patterns in complaints published by the US road safety agency (NHTSA). AI agents then gather the evidence, and a person decides whether to open a case.

![A warning about the engine of the 2026 Honda Odyssey. The agents wrote one sentence about the failure, and the quotes are marked in the complaints of the drivers.](docs/images/case.png)

The warnings are tested by replaying the past: the system goes back to a month, sees only what was known then, and names 20 vehicle parts. Real recalls show which ones were right.

The last test covers 2015 to 2018, four years that nobody had looked at, and its [plan](docs/decisions/0028-a-second-final-test.md) was written down first. **One warning in eight was followed by a recall of that part within 12 months.** For a random pick it was one in 29, and for the parts with the most complaints one in 13. A formula with one line did almost as well as our model, and the [stage 3 guide](docs/stage-3-detection.md) shows where. Anybody can [repeat this test](docs/stage-3-detection.md#8-run-it-yourself) in six minutes.

**The next test is running in public.** The 20 warnings of November 2026 were published on January 1, 2027, and do not change any more. [The website](https://josephkpaul.github.io/Showcase-Project/) counts [how many come true](docs/decisions/0034-a-test-that-everybody-can-watch.md).

**How it works.** Databricks loads the real complaints, recalls and investigations, and how many vehicles of each model were built. A text model names the part when the driver did not, a second model ranks the vehicle parts, and a search finds past recalls that match a driver's story. For each warning, AI agents read the complaints and draft a case. Code looks up every quote, a second model looks for the source of [every claim](docs/decisions/0032-every-claim-needs-a-source.md), and a past recall counts only if two models agree that it is the same failure. An investigator watches them work, reads the evidence and decides, and an audit trail keeps every step. The whole system runs with Docker Compose or on Kubernetes, with monitoring.

The search for past recalls was tested on 278 real complaints in which the driver had named the recall. With that hint removed, **the right recall came first for 69% of them**, against 23% for a blind guess. When it looks for similar failures on other vehicles, 70% of the first five results are about the right part, against 8% by chance.

The agents were tested once on 240 warnings from 2025. In 39 cases a recall followed, and **the agents had named the failure in 27 of them**. Many recalls sound alike, so we also measured luck: 15 of these 39 sentences would have fitted a recall of another maker too. We also attacked our own system with planted instructions. Without protection, 24 of 160 attacks worked, and **with all protections none did**.

New versions are released while people work. On every push, a program uses the system on a Kubernetes cluster while one good and two broken versions are released, and it counts what goes wrong: **in 2,356 clicks and 38 investigations, nothing failed**, and Kubernetes went back to the old version by itself. The [stage 7 guide](docs/stage-7-operations.md) also shows what does fail, for example 2 of 66 clicks when the only database dies.

One example from the real data: before Ram recalled the brakes of its 2018 Ram 2500 in November 2024, drivers had filed 1,630 brake complaints, the first of them 57 months earlier.

## Run it

You need Docker Desktop with Docker Compose. Then:

```
docker compose up --build
```

Open <http://localhost:3000> and sign in as `investigator` with the password `local-dev-only`. You see 20 real warnings of November 2026. Open the Honda Odyssey, third on the list, and click **Let the agents investigate**. To stop, press `Ctrl+C`, then run `docker compose down`.

This needs no account, because a real investigation of each of the 20 is recorded in the project. The [stage 6 guide](docs/stage-6-product.md#7-run-it-yourself) has a demonstration of three minutes, and it shows how to use the real models with a free Databricks workspace.

## What is inside

[The whole system on one page](docs/architecture.md) has a picture and the decisions with the largest effect. [What can go wrong](docs/risks.md) lists the risks, and what is still open.

| Part | Technology | Job |
| --- | --- | --- |
| `services/web` | React, TypeScript, nginx | The investigator's page: warnings, live steps, marked quotes, decision |
| `services/case-service` | Java, Spring Boot, Spring Security, Flyway | Cases, roles, decisions, and an audit trail that can only grow |
| `services/agent-api` | Python, FastAPI, LangGraph, LangChain | Investigates a warning: finds planted instructions, drafts a case, looks for the source of every quote and claim, and lists the recalls that two models call the same failure |
| `services/evidence` | Python, Model Context Protocol (MCP) | Offers the data to agents as three tools that can only read |
| `postgres` | PostgreSQL, pgvector | Cases, and the search for similar ones. The same tables work in Lakebase, the PostgreSQL inside Databricks |
| `raw-archive` | SeaweedFS (S3 API) | Local S3 storage for original files |
| `deploy/recall-radar` | Kubernetes, Helm | Two copies of each service, releases without a pause, network rules, a nightly backup, and the way back when a release fails |
| `deploy/monitoring` | OpenTelemetry, Grafana, Prometheus, Tempo, Loki | One dashboard, one trace through all services, the price of each investigation, three alarms |
| `data/fetcher` | Python | Downloads NHTSA files and keeps every original |
| `data/pipeline` | Databricks, PySpark, Auto Loader, Delta Lake | Turns the files into clean tables |
| `data/part_reader` | scikit-learn, PyTorch, MLflow, Model Serving | Reads a complaint and names the vehicle part |
| `data/detection` | scikit-learn, MLflow, Unity Catalog | Ranks vehicle parts by how likely a recall is, and tests this on past years |
| `data/search` | Databricks AI Search, open embedding models, MLflow | Finds past recalls: a language model rewrites the question, then a search by words and by meaning, tested on real questions |
| `data/dashboard` | Databricks AI/BI dashboard | Shows the warnings, and complaints before each recall |

The `data` parts run in Databricks Free Edition. The guides of [stage 2](docs/stage-2-data.md), [stage 3](docs/stage-3-detection.md), [stage 4](docs/stage-4-retrieval.md) and [stage 5](docs/stage-5-agents.md) show how to run them.

## Test it

| Part | Commands |
| --- | --- |
| `services/agent-api` | `uv sync`, then `uv run pytest` |
| `services/evidence` | `uv sync`, then `uv run pytest` (needs Java 17 or newer, for Spark) |
| `services/case-service` | `mvn verify` (needs Docker, because it starts a real database) |
| `services/web` | `npm ci`, then `npm test` |
| The public website | `npx playwright install firefox webkit`, `npm run demo`, then `npm run demo:e2e` in `services/web`. It visits the website with three browsers |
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
- [Decision records](docs/decisions/), with the reasons and sources for each choice
