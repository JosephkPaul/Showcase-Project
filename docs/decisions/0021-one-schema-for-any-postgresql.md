# Decision 21: one set of tables for any PostgreSQL

**Decision:** the cases, the drafts, the audit trail and the vectors live in one ordinary PostgreSQL with pgvector. The same migration files work in the container on a laptop and in Lakebase, the PostgreSQL inside Databricks. The demonstration uses the container.

## Where the cases live

- **Option A: only Lakebase.** Nothing to run, and the list of warnings is copied by Databricks. But then the demonstration needs a network, an account and a password that expires after an hour.
- **Option B: only a container.** Simple, but somebody must carry the monthly list from Databricks to it.
- **Option C: one set of tables that works in both.** The name of the table with the warnings is a setting. Everything else is the same.

We chose C, and tried it instead of believing it. On December 30, 2026, both migration files ran in Lakebase (PostgreSQL 17.12, pgvector 0.8.7) without a change. The import made 200 cases from the copied list, the vector search answered, and the trigger refused to change the trail. We ran these statements in the SQL editor of Lakebase. The case service itself has not been connected to it.

One thing had to change first. A table in Databricks can hold a list of texts, and the copy arrives in PostgreSQL as JSON. So the column `reasons` is JSON in the container too, and the import turns it back into a list.

## Where the vectors live

- **Option A: a vector database.** Built for millions of vectors. Here it would be a second copy of the truth.
- **Option B: Databricks AI Search.** We use it for the 13,865 past recalls, where words and meaning count together. But it knows nothing about the status of a case.
- **Option C: pgvector, next to the cases.** One statement asks for a similar failure *and* for a case that a person has decided.

We chose C, **without an index**. Then pgvector compares with every row and always finds the true neighbours. An index is faster, but it can miss some. We expect 20 cases a month, and for a few thousand rows the exact way takes milliseconds.

## What it costs

- **We may only use what both sides know.** This is easy with plain PostgreSQL, and it would hurt with rare extensions.
- **The list is copied as a whole each time.** For 200 rows this is the simplest way. For millions, copy only the changes.

## How to connect the case service to Lakebase

1. Deploy the bundle in `data`. It creates the project `recall-radar` and the copy `product.warnings`.
2. In Lakebase, create a role for the service, with its own password. It needs to read `product.warnings` and to create tables in a schema of its own.
3. Start the service with `SPRING_DATASOURCE_URL`, `SPRING_DATASOURCE_USERNAME` and `SPRING_DATASOURCE_PASSWORD` of that role, and with `RECALL_RADAR_WARNINGS_TABLE=product.warnings`.

## When to choose differently

If the service runs in the cloud next to Databricks, use Lakebase from the first day. If there are more than about a hundred thousand drafts, add an HNSW index and measure how many neighbours it misses.

## Sources

- pgvector, [Exact and approximate search](https://github.com/pgvector/pgvector#indexing)
- Databricks, [Synced tables](https://docs.databricks.com/aws/en/oltp/projects/sync-tables)
- Databricks, [Lakebase projects as code](https://docs.databricks.com/aws/en/oltp/projects/manage-with-bundles)
