"""Runs in Databricks: replays past years, then trains the model and writes today's warnings."""

import argparse
from datetime import date

import mlflow
from databricks.sdk.runtime import spark

from detection.compare import compare, interval, outcomes, promises, summarize, with_names
from detection.context import with_open_investigation, with_vehicles_built
from detection.history import build_history
from detection.published import COLUMNS, scorecard
from detection.today import final_model, warnings, weights

MONTHLY = """
SELECT make, model, model_year, component_group, month, sum(complaints) AS complaints,
       sum(crashes) AS crashes, sum(fires) AS fires, sum(injured) AS injured, sum(deaths) AS deaths
FROM (
  SELECT * FROM {catalog}.gold.monthly_complaints
  UNION ALL
  -- Complaints filed without a part, where the text model could name it.
  SELECT make, model, model_year, part, trunc(received_date, 'month'), 1,
         int(crash), int(fire), injured, deaths
  FROM {catalog}.silver.complaints JOIN {catalog}.gold.suggested_parts USING (complaint_id)
  WHERE product_type = 'V'
)
GROUP BY ALL
"""


def log_replay(history, alerts, options):
    results = summarize(alerts, history)
    print(results.round(3).to_string(index=False))
    measures = ["precision", "caught", "median_lead_months"]
    means = results.groupby("way", sort=False)[measures].mean()
    print(means.sort_values("precision").round(3).to_string())
    print(promises(alerts).round(3).to_string())
    with mlflow.start_run(run_name=f"replay {options.years[0]} to {options.years[-1]}"):
        mlflow.log_params({"years": options.years, "alerts_per_month": options.per_month})
        for way, row in means.iterrows():
            with mlflow.start_run(run_name=way, nested=True):
                mlflow.log_metrics(row.dropna().to_dict())
        for measure, rows in outcomes(alerts, history).items():
            for other in ("count", "surge", "trees", "simpler"):
                low, high = interval(rows, history, "model", other)
                print(f"{measure}, model minus {other}: {low:+.3f} to {high:+.3f}")
                name = f"{measure}_more_than_{other}"
                mlflow.log_metrics({f"{name}_low": low, f"{name}_high": high})
    return results


def train(history, options):
    model, priors, rows, answers = final_model(history)
    with mlflow.start_run(run_name="final model"):
        mlflow.log_params({"examples": len(rows), "recalled": int(answers.sum())})
        mlflow.sklearn.log_model(
            model,
            name="model",
            input_example=rows.head(3),
            # Written by hand, because the guessed list named two versions of one package.
            pip_requirements=["mlflow>=3.19,<4", "scikit-learn>=1.10,<2", "pandas>=2.2,<4"],
            registered_model_name=f"{options.catalog}.ml.recall_risk",
        )
    print(weights(model).head(12).round(2).to_string())
    return model, priors


def save(table, name, comment, options):
    path = f"{options.catalog}.gold.{name}"
    frame = spark.createDataFrame(table)
    frame.write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(path)
    spark.sql(f"COMMENT ON TABLE {path} IS '{comment}'")


def publish(current, recalls, options):
    """Keeps the first places of a month for ever. A list that is there already never changes."""
    path = f"{options.catalog}.gold.published_warnings"
    newest = current.head(options.per_month)[COLUMNS].assign(published_on=date.today())
    spark.createDataFrame(newest).createOrReplaceTempView("newest")
    spark.sql(f"CREATE TABLE IF NOT EXISTS {path} AS SELECT * FROM newest WHERE false")
    new = f"month NOT IN (SELECT month FROM {path})"
    spark.sql(f"INSERT INTO {path} BY NAME SELECT * FROM newest WHERE {new}")
    lists = scorecard(spark.read.table(path).toPandas(), recalls)
    print(lists.to_string(index=False))
    save(lists, "scorecard", "How many warnings of each published list came true", options)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--catalog", required=True)
    parser.add_argument("--experiment", required=True)
    parser.add_argument("--years", type=int, nargs="+", required=True)
    parser.add_argument("--per-month", type=int, default=20)
    parser.add_argument("--replay-only", action="store_true")
    parser.add_argument("--without-suggested-parts", action="store_true")
    options = parser.parse_args()
    mlflow.set_registry_uri("databricks-uc")
    mlflow.set_experiment(options.experiment)

    if options.without_suggested_parts:
        monthly = spark.read.table(f"{options.catalog}.gold.monthly_complaints").toPandas()
    else:
        monthly = spark.sql(MONTHLY.format(catalog=options.catalog)).toPandas()
    recalls = spark.read.table(f"{options.catalog}.gold.first_recalls").toPandas()
    history = build_history(monthly, recalls)
    print(len(history.cells), "vehicle parts,", history.months[0], "to", history.months[-1])

    alerts = compare(history, options.years, options.per_month)
    results = log_replay(history, alerts, options)
    if options.replay_only:
        return
    save(results, "replay_results", "How each way of ranking did in past years", options)
    named = with_names(alerts, history)
    save(named, "replay_alerts", "Every warning of the replay, and when a recall followed", options)
    model, priors = train(history, options)
    current = warnings(history, model, priors)
    built = spark.read.table(f"{options.catalog}.gold.vehicles_built").toPandas()
    current = with_vehicles_built(current, history, built)
    investigations = spark.read.table(f"{options.catalog}.silver.investigations").toPandas()
    current = with_open_investigation(current, investigations)
    print(current.head(20).to_string(index=False))
    save(current, "warnings", "Vehicle parts where a recall looks most likely", options)
    publish(current, recalls, options)


if __name__ == "__main__":
    main()
