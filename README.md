# Recall Radar

Early warning of vehicle safety defects from public driver complaints. Recall Radar looks for unusual patterns in complaints published by the US road safety agency (NHTSA). AI agents then gather the evidence, and a person decides whether to open a case.

The warnings are tested by replaying the past: the system goes back to a month, sees only what was known then, and names 20 vehicle parts. Real recalls show which ones were right.

On 2024 and 2025, which the model had never seen, **17.5% of its warnings were followed by a recall within 12 months**. Listing the parts with the most complaints was right 10% of the time, and a random pick 3%. The [stage 3 guide](docs/stage-3-detection.md) shows the full comparison, including where a simple rule came close.

**Status: stage 4 of 8.** Databricks loads the real complaints and recalls, a text model names the part when the driver did not, a second model ranks the vehicle parts, and a search finds past recalls that match a driver's story. The services start and connect, but the AI agents and the analyst's workspace are still to come.

The search for past recalls was tested on 278 real complaints in which the driver had named the recall. With that hint removed, **the right recall came first for 69% of them**, against 23% for a blind guess. When it looks for similar failures on other vehicles, 70% of the first five results are about the right part, against 8% by chance.

One example from the real data: before Ram recalled the brakes of its 2018 Ram 2500 in November 2024, drivers had filed 1,630 brake complaints, the first of them 57 months earlier.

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
| `data/part_reader` | scikit-learn, PyTorch, MLflow, Model Serving | Reads a complaint and names the vehicle part |
| `data/detection` | scikit-learn, MLflow, Unity Catalog | Ranks vehicle parts by how likely a recall is, and tests this on past years |
| `data/search` | Databricks AI Search, open embedding models, MLflow | Finds past recalls: a language model rewrites the question, then a search by words and by meaning, tested on real questions |
| `data/dashboard` | Databricks AI/BI dashboard | Shows the warnings, and complaints before each recall |

The `data` parts run in Databricks Free Edition. The guides of [stage 2](docs/stage-2-data.md), [stage 3](docs/stage-3-detection.md) and [stage 4](docs/stage-4-retrieval.md) show how to run them.

## Test it

| Part | Commands |
| --- | --- |
| `services/agent-api` | `uv sync`, then `uv run pytest` (needs Docker, because it starts a real database) |
| `services/case-service` | `mvn verify` (needs Docker, because it starts a real database) |
| `services/web` | `npm ci`, then `npm test` |
| `data/fetcher` | `uv sync`, then `uv run pytest` (needs Docker, because it starts a real S3 store) |
| `data/pipeline` | `uv sync`, then `uv run pytest` (needs Java 17 or newer, for Spark) |
| `data/detection`, `data/part_reader`, `data/search` | `uv sync`, then `uv run pytest` |

GitHub runs all of these on every push, then starts the whole system and checks it.

## Rules of the project

- Public data only. No employer or client material.
- Complaints are unverified. The system says "worth investigating", never "this car is defective".
- Free, long-term tools only.

## Learn it

- [Stage 1: foundation](docs/stage-1-foundation.md)
- [Stage 2: vehicle complaint data](docs/stage-2-data.md)
- [Stage 3: early warnings](docs/stage-3-detection.md)
- [Stage 4: finding past recalls](docs/stage-4-retrieval.md)
- [Decision records](docs/decisions/), with the reasons and sources for each choice
