"""Runs in Databricks: which small open model understands complaints best?

Every question is compared with every recall, without a search index. That is slow for millions of
texts, but exact, and it needs no service.
"""

import argparse
import time

import mlflow
import numpy as np
import pandas as pd
from databricks.sdk.runtime import spark

from search.embed import Embedder, embed_table, keep_model, places
from search.judge import gain, judge
from search.questions import load_questions


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--catalog", required=True)
    parser.add_argument("--experiment", required=True)
    parser.add_argument("--models", nargs="+", required=True)
    options = parser.parse_args()
    mlflow.set_experiment(options.experiment)

    table = spark.table(f"{options.catalog}.gold.recall_documents")
    documents = table.select("campaign", "text", "vehicles").toPandas()
    questions, _ = load_questions(spark, options.catalog, documents)
    print(f"{len(questions)} questions about {questions.answer.nunique()} recalls")
    row = {campaign: number for number, campaign in enumerate(documents.campaign)}
    answers = questions.answer.map(row).to_numpy()
    vehicles = documents.vehicles.str.split().map(set)
    allowed = np.array([[vehicle in v for v in vehicles] for vehicle in questions.vehicle])
    count = allowed.sum(axis=1)
    print(f"typical number of recalls for one vehicle: {np.median(count):.0f}")
    print(f"in the top 5 by luck, vehicle known: {np.minimum(1, 5 / count).mean():.3f}")
    print(f"in first place by luck, vehicle known: {(1 / count).mean():.3f}")

    tried = {}
    with mlflow.start_run(run_name="embedding models"):
        for model in options.models:
            files = keep_model(model, f"/Volumes/{options.catalog}/ml/open_models")
            embedder = Embedder(model, files)
            begin = time.time()
            numbers = embed_table(table, model, files).toPandas().set_index("campaign").embedding
            texts = np.stack(numbers.loc[documents.campaign])
            per_second = len(texts) / (time.time() - begin)
            begin = time.time()
            asked = embedder.questions(questions.question.tolist())
            seconds = (time.time() - begin) / len(asked)
            for know_vehicle in (False, True):
                name = f"{model}, {'vehicle known' if know_vehicle else 'words only'}"
                place = places(asked, texts, answers, allowed if know_vehicle else None)
                tried[name] = pd.DataFrame(
                    {"answer": questions.answer, "place": place, "seconds": seconds}
                )
                result = judge(tried[name]) | {"texts_per_second": per_second}
                print(name, {k: round(v, 3) for k, v in result.items()}, flush=True)
                with mlflow.start_run(run_name=name, nested=True):
                    mlflow.log_params({"model": model, "vehicle": know_vehicle})
                    mlflow.log_metrics(result)

    first = list(tried)[:2]
    for name in list(tried)[2:]:
        start = first[name.endswith("vehicle known")]
        low, high = gain(tried[name], tried[start])
        print(f"{name} minus {start}: {low:+.3f} to {high:+.3f}")


if __name__ == "__main__":
    main()
