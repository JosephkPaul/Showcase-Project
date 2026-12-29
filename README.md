# Recall Radar

Early warning of vehicle safety defects from public driver complaints. Recall Radar looks for unusual patterns in complaints published by the US road safety agency (NHTSA). AI agents then gather the evidence, and a person decides whether to open a case.

The results will be tested by replaying past complaints and checking whether the system would have flagged a defect before its real recall.

**Status: stage 1 of 8.** The services start, connect and report their health. There is no vehicle data, detection or AI yet.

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
| `raw-archive` | SeaweedFS (S3 API) | Dated copies of every downloaded file |

Databricks will hold the data pipelines, models and document search from stage 2.

## Test it

| Part | Commands |
| --- | --- |
| `services/agent-api` | `uv sync`, then `uv run pytest` |
| `services/case-service` | `mvn verify` (needs Docker, because it starts a real database) |
| `services/web` | `npm ci`, then `npm test` |

GitHub runs all of these on every pull request, then starts the whole system and checks it.

## Rules of the project

- Public data only. No employer or client material.
- Complaints are unverified. The system says "worth investigating", never "this car is defective".
- Free, long-term tools only.

## Learn it

- [Stage 1: foundation](docs/stage-1-foundation.md)
- [Decision records](docs/decisions/)
