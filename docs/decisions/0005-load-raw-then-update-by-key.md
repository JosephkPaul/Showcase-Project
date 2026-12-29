# Decision 5: load raw lines, then update by key

**Decision:** Auto Loader copies each line unchanged into bronze. The rules run between bronze and silver, and lines that break one are set aside with the reason. AUTO CDC then keeps the newest version of each record in silver.

## Why bronze keeps plain text

If columns were split and converted while loading, a surprise in the file could lose data or stop the load. With the untouched line stored, every mistake in the cleaning code can be fixed and run again. Databricks recommends the same: keep bronze fields as text and check them later.

## Why Auto Loader

| Option | Fits when |
| --- | --- |
| COPY INTO | Thousands of files, loaded with SQL |
| **Auto Loader** | Files keep arriving, up to millions, and the load is part of a streaming pipeline |

With three files a week, COPY INTO would also work. Auto Loader wins here because it remembers which files it has read, and it feeds the rest of the pipeline directly, so only new lines are processed.

## Why AUTO CDC

| Option | Problem |
| --- | --- |
| Replace the table each time | Loses records that NHTSA withdraws, and any trace of them |
| Hand-written MERGE | We would have to handle late and repeated rows ourselves |
| AUTO CDC FROM SNAPSHOT | Treats every missing record as deleted. Our complaints come in two files that are updated separately |
| **AUTO CDC** | Keeps the newest version by key and order, and ignores older versions that arrive late |

## Why our own key

NHTSA numbers each row, but that number can change between files. The key is built from what the row is about: the complaint number, product, make, model, year and part. In the first full load, 649,815 complaint rows became 649,738 records. Of the others, 75 were repeats and 2 named no part.

Recalls repeat much more: 250,329 rows became 115,676 records, because NHTSA adds a row for every part number, tire size and production period. Those details are merged in silver and stay available in bronze.

## What it costs

- Withdrawn complaints stay in silver. The snapshot column shows when a record was last seen.
- Only the newest version of a record is in silver. Older versions have to be read from bronze.

## Sources

- Databricks, [Medallion architecture](https://docs.databricks.com/aws/en/lakehouse/medallion)
- Databricks, [Loading from cloud storage](https://docs.databricks.com/aws/en/ingestion/cloud-object-storage/)
- Databricks, [AUTO CDC](https://docs.databricks.com/aws/en/ldp/cdc)
