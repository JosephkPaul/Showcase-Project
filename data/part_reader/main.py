"""Runs in Databricks: trains the model, and replaces the old one only if the new one is as good."""

import argparse
from pathlib import Path

import mlflow
import pandas as pd
from databricks.sdk.runtime import spark
from mlflow.exceptions import MlflowException

from part_reader.answer import PartReader, best_parts
from part_reader.examples import QUERY, UNKNOWN, one_known_part, split_by_time
from part_reader.judge import judge
from part_reader.words import word_model

SURE = 0.8


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--catalog", required=True)
    parser.add_argument("--experiment", required=True)
    options = parser.parse_args()
    mlflow.set_registry_uri("databricks-uc")
    mlflow.set_experiment(options.experiment)
    name = f"{options.catalog}.ml.part_reader"

    complaints = spark.sql(QUERY.format(catalog=options.catalog)).toPandas()
    train, _, test = split_by_time(one_known_part(complaints), "2025-01-01", "2025-01-01")
    model = word_model().fit(train.text, train.part)
    scores = judge(model.predict_proba(test.text), model.classes_, test.part)
    print(len(train), "training", len(test), "test", scores)

    old = approved(name)
    old_scores = old and judge(old.predict_proba(test.text), old.classes_, test.part)
    print("approved model on the same test:", old_scores)

    with mlflow.start_run(run_name="word model"):
        mlflow.log_params({"train_rows": len(train), "test_rows": len(test), "test_from": "2025"})
        mlflow.log_metrics(scores)
        example = pd.DataFrame({"text": test.text.head(2).tolist()})
        saved = mlflow.pyfunc.log_model(
            name="model",
            python_model=PartReader(model),
            code_paths=[str(Path(__file__).parent / "part_reader")],
            input_example=example,
            signature=mlflow.models.infer_signature(example, best_parts(model, example.text)),
            pip_requirements=["mlflow>=3.19,<4", "scikit-learn>=1.10,<2", "pandas>=2.2,<4"],
            registered_model_name=name,
        )
    # Half a point is within the noise. Anything worse keeps the old model in place.
    if old_scores and scores["accuracy"] < old_scores["accuracy"] - 0.005:
        raise SystemExit("The new model is worse, so the approved one stays.")
    version = saved.registered_model_version
    mlflow.MlflowClient().set_registered_model_alias(name, "approved", version)
    print("approved version", version)

    unknown = complaints[complaints.parts.map(lambda parts: set(parts) == {UNKNOWN})]
    guesses = best_parts(model, unknown.text).assign(complaint_id=unknown.complaint_id.to_numpy())
    sure = guesses.loc[guesses.chance >= SURE, ["complaint_id", "part", "chance"]]
    print(len(guesses), "without a part,", len(sure), "now have one")
    path = f"{options.catalog}.gold.suggested_parts"
    frame = spark.createDataFrame(sure)
    frame.write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(path)
    spark.sql(f"COMMENT ON TABLE {path} IS 'Parts the model named where the driver did not'")


def approved(name):
    try:
        return mlflow.pyfunc.load_model(f"models:/{name}@approved").unwrap_python_model().model
    except MlflowException:
        return None


if __name__ == "__main__":
    main()
