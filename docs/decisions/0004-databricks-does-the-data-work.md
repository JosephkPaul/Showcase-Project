# Decision 4: Databricks does the data work, once a week

**Decision:** the download, tables and later the detection model run in Databricks Free Edition. One job runs the fetcher and then the pipeline. It is planned weekly.

## Options

1. PostgreSQL and Python scripts on a laptop.
2. Spark and Delta Lake installed by hand.
3. Databricks Free Edition.

## Why option 3

- **It is free without an end date.** The other free way in is a trial, which stops.
- **It brings the parts a data team would otherwise have to run:** job scheduling, table history, access rules and lineage.
- **The size alone does not justify it, and that is worth saying.** About 900,000 rows fit easily in PostgreSQL. The reasons are the full history of repeated files, the later model tracking and document search in the same place, and practice with the tools a larger team would use.

### Why the fetcher runs inside Databricks

The first plan was to download on a laptop, because Free Edition limits which websites can be reached. A test showed that the NHTSA site is reachable. Running it there means the data stays current even when the laptop is off. If NHTSA is ever blocked, the same fetcher still runs anywhere else.

### Why weekly

Each NHTSA file repeats all earlier rows, so every run adds the full 900,000 rows to the raw tables. Defects build up over months. Daily runs would use seven times the storage and quota to learn very little sooner. Databricks gives the same advice for sources that change little.

## What it costs

- A daily usage limit, one small SQL warehouse and one running pipeline of each type.
- Free Edition is for non-commercial use. A real product would need a paid workspace.
- If the daily limit is reached, computing stops until the next day. The data is kept.

## Sources

- Databricks, [Free Edition limitations](https://docs.databricks.com/aws/en/getting-started/free-edition-limitations)
- Databricks, [Pipeline best practices](https://docs.databricks.com/aws/en/ldp/best-practices/)
