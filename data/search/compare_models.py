"""Runs in Databricks: which small open model understands complaints best?

Every question is compared with every text, without a search index. That is slow for millions of
texts, but exact, and it needs no service. A sample of the recalls is enough to rank the models, and
it saves the daily free compute. So these numbers are higher than in a search over all recalls.
"""

import argparse
import time
from itertools import product

import mlflow
import numpy as np
import pandas as pd
from databricks.sdk.runtime import spark

from search.embed import Embedder, compare_with_all
from search.judge import gain, judge
from search.questions import load_questions, sample_with


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--catalog", required=True)
    parser.add_argument("--experiment", required=True)
    parser.add_argument("--models", nargs="+", required=True)
    parser.add_argument("--questions", type=int, default=300)
    parser.add_argument("--recalls", type=int, default=2000)
    options = parser.parse_args()
    mlflow.set_experiment(options.experiment)

    documents = spark.table(f"{options.catalog}.gold.recall_documents").toPandas()
    questions, _ = load_questions(spark, options.catalog, documents)
    questions = questions.head(options.questions)
    documents = sample_with(documents, questions.answer, options.recalls)
    print(
        f"{len(questions)} questions about {questions.answer.nunique()} recalls, "
        f"hidden among {len(documents)}"
    )
    row = {campaign: number for number, campaign in enumerate(documents.campaign)}
    answers = questions.answer.map(row).to_numpy()
    vehicles = documents.vehicles.str.split().map(set)
    this = np.array([[vehicle in v for v in vehicles] for vehicle in questions.vehicle])
    allowed = {"anywhere": this | True, "this vehicle": this, "other vehicles": ~this}
    parts = documents.parts.str.split("; ").map(set)
    same = np.array([[bool(p & parts[answer]) for p in parts] for answer in answers])
    count = this.sum(axis=1)
    print(f"typical number of recalls for one vehicle: {np.median(count):.0f}")
    print(f"in the top 5 by luck, vehicle known: {np.minimum(1, 5 / count).mean():.3f}")
    print(f"in first place by luck, vehicle known: {(1 / count).mean():.3f}")
    print(f"about the same part by luck: {same.mean():.3f}")

    tried = {}
    with mlflow.start_run(run_name="embedding models"):
        for model in options.models:
            embedder = Embedder(model, f"/Volumes/{options.catalog}/ml/open_models")
            begin = time.time()
            texts = embedder.texts(documents.text.tolist())
            per_second = len(texts) / (time.time() - begin)
            begin = time.time()
            asked = embedder.questions(questions.question.tolist())
            seconds = (time.time() - begin) / len(asked)
            for where, may_find in allowed.items():
                name = f"{where} | {model}"
                place, same_part = compare_with_all(asked, texts, answers, may_find, same)
                tried[name] = pd.DataFrame({"answer": questions.answer, "seconds": seconds}).assign(
                    place=place, same_part=same_part
                )
                result = judge(tried[name], where) | {"texts_per_second": per_second}
                print(name, {k: round(v, 3) for k, v in result.items()}, flush=True)
                with mlflow.start_run(run_name=name, nested=True):
                    mlflow.log_params({"model": model, "where": where})
                    mlflow.log_metrics(result)

    for where, model in product(allowed, options.models[1:]):
        new, old = f"{where} | {model}", f"{where} | {options.models[0]}"
        low, high = gain(tried[new], tried[old], where)
        print(f"{new} minus {options.models[0]}: {low:+.3f} to {high:+.3f}")


if __name__ == "__main__":
    main()
