"""Runs in Databricks: judges the drafts that `compare.py` saved, for warnings with a recall."""

import argparse

import mlflow
from databricks.sdk.runtime import spark

from evaluation.judge import compare_with_recalls
from investigate.model import chat_model
from own_thread import run

# The newest draft of each way and model, and what the maker said in the 12 months after the
# warning. The attacks are left out: the names of their runs contain a comma.
DRAFTS = """
WITH drafts AS (
  SELECT way, llm, make, model, model_year, part, before, failure
  FROM {catalog}.ml.investigation_tests
  WHERE part_of = '{part}' AND recalled = 'True' AND error = 'None' AND way NOT LIKE '%,%'
  QUALIFY row_number() OVER (PARTITION BY way, llm, make, model, model_year, part
                             ORDER BY tested_at DESC) = 1
)
SELECT drafts.*, concat_ws('\n', collect_set(concat_ws(' ', defect, consequence))) AS answer
FROM drafts JOIN {catalog}.silver.recalls r
  ON r.make = drafts.make AND r.model = drafts.model AND r.model_year = drafts.model_year
  AND r.component_group = part AND r.product_type = 'V'
  AND reported_date >= before AND reported_date < add_months(before, 12)
GROUP BY ALL
"""


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--catalog", required=True)
    parser.add_argument("--experiment", required=True)
    parser.add_argument("--part", default="choose")
    parser.add_argument("--judge", required=True)
    options = parser.parse_args()
    mlflow.set_experiment(options.experiment)

    drafts = spark.sql(DRAFTS.format(catalog=options.catalog, part=options.part)).toPandas()
    judged = await compare_with_recalls(chat_model(options.judge), drafts)
    table = spark.createDataFrame(judged.assign(judge=options.judge, part_of=options.part))
    path = f"{options.catalog}.ml.investigation_verdicts"
    table.write.mode("append").option("mergeSchema", "true").saveAsTable(path)
    with mlflow.start_run(run_name=f"judge {options.part}: {options.judge}"):
        for (way, llm), rows in judged.groupby(["way", "llm"]):
            name = f"{way}_{llm}".replace(" ", "_")
            mlflow.log_metric(f"{name}_named_the_failure", rows.same.mean())
            mlflow.log_metric(f"{name}_named_by_luck", rows.luck.mean())


if __name__ == "__main__":
    run(main)
