"""Runs in Databricks: replays past years, then trains the model and writes today's warnings."""

import argparse

import mlflow
import numpy as np
import pandas as pd
from databricks.sdk.runtime import spark

from detection.compare import FIRST_MONTH, compare, interval, summarize
from detection.history import CELL, build_history
from detection.model import HORIZON, examples, features, reasons, risk_model
from detection.replay import candidates
from detection.scores import fit_priors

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
    with mlflow.start_run(run_name=f"replay {options.years[0]} to {options.years[-1]}"):
        mlflow.log_params({"years": options.years, "alerts_per_month": options.per_month})
        for way, row in means.iterrows():
            with mlflow.start_run(run_name=way, nested=True):
                mlflow.log_metrics(row.dropna().to_dict())
        for other in ("count", "surge", "trees"):
            low, high = interval(alerts, history, "model", other)
            print(f"model minus {other}: {low:+.3f} to {high:+.3f}")
            mlflow.log_metrics({f"better_than_{other}_low": low, f"better_than_{other}_high": high})
    return results


def train(history, options):
    """The final model learns from every month whose answers are complete."""
    last = len(history.months) - 1
    priors = fit_priors(history, last - 1)
    rows, answers = examples(history, range(FIRST_MONTH, last - HORIZON + 1), priors)
    model = risk_model().fit(rows, answers)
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
    weights = pd.Series(model[-1].coef_[0], model[0].get_feature_names_out())
    print(weights.sort_values(key=np.abs, ascending=False).head(12).round(2).to_string())
    return model, priors


def warnings(history, model, priors, most=200):
    """The current month is not finished, so the last full month is used."""
    month = len(history.months) - 2
    rows = features(history, month, priors)
    chance = model.predict_proba(rows)[:, 1]
    best = np.flatnonzero(candidates(history, month))
    best = best[np.argsort(-chance[best])[:most]]
    numbers = rows.loc[best, ["last_3_months", "last_12_months", "crashes", "fires", "injured"]]
    return pd.concat([history.cells.loc[best, CELL], numbers.astype(int)], axis=1).assign(
        chance=chance[best],
        reasons=reasons(model, rows.loc[best]),
        month=history.months[month].to_timestamp().date(),
    )


def save(table, name, comment, options):
    path = f"{options.catalog}.gold.{name}"
    frame = spark.createDataFrame(table)
    frame.write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(path)
    spark.sql(f"COMMENT ON TABLE {path} IS '{comment}'")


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
    model, priors = train(history, options)
    current = warnings(history, model, priors)
    print(current.head(20).to_string(index=False))
    save(current, "warnings", "Vehicle parts with the highest chance of a recall", options)


if __name__ == "__main__":
    main()
