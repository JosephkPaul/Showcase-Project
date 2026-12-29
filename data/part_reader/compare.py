"""Runs in Databricks, by hand: three ways to read a complaint, judged on complaints from 2024."""

import argparse
import time

import mlflow
import numpy as np
from databricks.sdk.runtime import spark

from part_reader.examples import QUERY, one_known_part, split_by_time
from part_reader.judge import judge


def make(way):
    if way == "words":
        from part_reader.words import word_model

        return word_model()
    if way == "cnn":
        from part_reader.cnn import CnnModel

        return CnnModel()
    from part_reader.language_model import LanguageModel

    return LanguageModel()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--catalog", required=True)
    parser.add_argument("--experiment", required=True)
    parser.add_argument("--ways", nargs="+", default=["words", "cnn", "language"])
    parser.add_argument("--rows", type=int, nargs="+", default=[5000])
    options = parser.parse_args()
    mlflow.set_experiment(options.experiment)

    complaints = spark.sql(QUERY.format(catalog=options.catalog)).toPandas()
    train, choose, _ = split_by_time(one_known_part(complaints), "2024-01-01", "2025-01-01")
    sample = choose.sample(min(20_000, len(choose)), random_state=0)
    for rows in options.rows:
        some = train.sample(min(rows, len(train)), random_state=0)
        for way in options.ways:
            with mlflow.start_run(run_name=f"{way}, {len(some)} rows"):
                begin = time.time()
                model = make(way).fit(some.text, some.part)
                minutes = (time.time() - begin) / 60
                chances = model.predict_proba(sample.text)
                scores = judge(chances, np.asarray(model.classes_), sample.part)
                mlflow.log_params({"way": way, "rows": len(some)})
                mlflow.log_metrics({**scores, "minutes": minutes})
            print(way, len(some), f"{minutes:.1f} min", {k: round(v, 3) for k, v in scores.items()})


if __name__ == "__main__":
    main()
