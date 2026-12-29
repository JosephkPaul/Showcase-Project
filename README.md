# Recall Radar

Early warning of vehicle safety defects from public driver complaints. Recall Radar looks for unusual patterns in complaints published by the US road safety agency (NHTSA). AI agents then gather the evidence, and a person decides whether to open a case.

The results will be tested by replaying past complaints and checking whether the system would have flagged a defect before its real recall.

**Status: stage 2 of 8.** The services start, connect and report their health. Databricks loads the real complaints and recalls and compares them. There is no detection model or AI yet.

A first result from the real data: before Ram recalled the brakes of its 2018 Ram 2500 in November 2024, drivers had filed 1,630 brake complaints, the first of them 57 months earlier.

## Run it

You need Docker Desktop with Docker Compose. Then:

```
docker compose up --build
```

Open <http://localhost:3000>. Both services should show **Running**. To stop, press `Ctrl+C`, then run `docker compose down`.

## What is inside

| Part | Technology | Job |
| --- | --- | --- |
| `services/web` | React, TypeScript, nginx | The analyst's workspace |
| `services/case-service` | Java, Spring Boot | System of record: cases, approvals, audit trail |
| `services/agent-api` | Python, FastAPI | Runs the investigation agents |
| `postgres` | PostgreSQL, pgvector | Case data and similar-case search |
| `raw-archive` | SeaweedFS (S3 API) | Local S3 storage for original files |
| `data/fetcher` | Python | Downloads NHTSA files and keeps every original |
| `data/pipeline` | Databricks, PySpark, Auto Loader, Delta Lake | Turns the files into clean tables |
| `data/dashboard` | Databricks AI/BI dashboard | Shows complaints before each recall |

The `data` parts run in Databricks Free Edition. [Stage 2](docs/stage-2-data.md) shows how to run them.

## Test it

| Part | Commands |
| --- | --- |
| `services/agent-api` | `uv sync`, then `uv run pytest` (needs Docker, because it starts a real database) |
| `services/case-service` | `mvn verify` (needs Docker, because it starts a real database) |
| `services/web` | `npm ci`, then `npm test` |
| `data/fetcher` | `uv sync`, then `uv run pytest` (needs Docker, because it starts a real S3 store) |
| `data/pipeline` | `uv sync`, then `uv run pytest` (needs Java 17 or newer, for Spark) |

GitHub runs all of these on every push, then starts the whole system and checks it.

## Rules of the project

- Public data only. No employer or client material.
- Complaints are unverified. The system says "worth investigating", never "this car is defective".
- Free, long-term tools only.

## Learn it

- [Stage 1: foundation](docs/stage-1-foundation.md)
- [Stage 2: vehicle complaint data](docs/stage-2-data.md)
- [Decision records](docs/decisions/), with the reasons and sources for each choice
