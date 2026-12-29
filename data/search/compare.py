"""Runs in Databricks: tries each way to search on real questions with known answers."""

import argparse
from itertools import product

import mlflow
import pandas as pd
from databricks.ai_search.client import AISearchClient
from databricks.sdk.runtime import spark

from build import index_name
from search.judge import gain, judge
from search.questions import QUERY, make_questions, split
from search.rewrite import databricks_chat, rewrite
from search.ways import WAYS, try_way


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--catalog", required=True)
    parser.add_argument("--endpoint", required=True)
    parser.add_argument("--experiment", required=True)
    parser.add_argument("--models", nargs="+", required=True)
    parser.add_argument("--ways", nargs="+", choices=WAYS, default=list(WAYS))
    parser.add_argument("--rewriter", help="Also try questions rewritten by this language model")
    parser.add_argument("--part", choices=["choose", "final"], default="choose")
    parser.add_argument("--questions", type=int, default=300)
    options = parser.parse_args()
    mlflow.set_experiment(options.experiment)

    complaints = spark.sql(QUERY.format(catalog=options.catalog)).toPandas()
    documents = spark.table(f"{options.catalog}.gold.recall_documents").toPandas()
    choose, final = split(make_questions(complaints, documents))
    print(f"{len(complaints)} complaints, {len(choose)} questions to choose, {len(final)} final")
    questions = {"choose": choose, "final": final}[options.part].head(options.questions).copy()
    words = ["question"]
    if options.rewriter:
        rewritten = rewrite(databricks_chat(options.rewriter), questions.question.tolist())
        questions["rewritten"] = rewritten
        questions["both_texts"] = questions.question + " " + questions.rewritten
        words += ["rewritten", "both_texts"]
    print(questions.head(3).to_dict("records"))

    client = AISearchClient(disable_notice=True)
    tried = {}
    with mlflow.start_run(run_name=f"search, {options.part}"):
        mlflow.log_params({"questions": len(questions), "recalls": questions.answer.nunique()})
        for model, way, asked, know_vehicle in product(
            options.models, options.ways, words, (False, True)
        ):
            # Keyword search does not use the embeddings, so one index is enough.
            if way == "keywords" and model != options.models[0]:
                continue
            index = client.get_index(options.endpoint, index_name(options.catalog, model))
            name = f"{way} | {model.removeprefix('databricks-')} | {asked} | "
            name += "vehicle known" if know_vehicle else "words only"
            tried[name] = try_way(index, questions, way, know_vehicle, asked)
            result = judge(tried[name])
            print(name, {k: round(v, 3) for k, v in result.items()}, flush=True)
            with mlflow.start_run(run_name=name, nested=True):
                mlflow.log_params(
                    {"way": way, "model": model, "words": asked, "vehicle": know_vehicle}
                )
                mlflow.log_metrics(result)

    simplest = list(tried)[:2]
    for name in tried:
        start = simplest[name.endswith("vehicle known")]
        low, high = gain(tried[name], tried[start])
        print(f"{name} minus {start}: {low:+.3f} to {high:+.3f}")

    places = pd.concat(
        [t.assign(way=name, question=questions.question) for name, t in tried.items()]
    )
    table = f"{options.catalog}.gold.search_trials_{options.part}"
    frame = spark.createDataFrame(places)
    frame.write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(table)
    spark.sql(f"COMMENT ON TABLE {table} IS 'Where each way to search put the right recall'")


if __name__ == "__main__":
    main()
