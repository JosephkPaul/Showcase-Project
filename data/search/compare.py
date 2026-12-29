"""Runs in Databricks: tries each way to search on real questions with known answers."""

import argparse
from itertools import product

import mlflow
import pandas as pd
from databricks.ai_search.client import AISearchClient
from databricks.sdk.runtime import spark

from search.embed import Embedder
from search.judge import TOP, gain, judge
from search.questions import load_questions
from search.rerank import Reranker
from search.rewrite import databricks_chat, rewrite
from search.ways import WAYS, try_way


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--catalog", required=True)
    parser.add_argument("--endpoint", required=True)
    parser.add_argument("--experiment", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--ways", nargs="+", choices=WAYS, default=list(WAYS))
    parser.add_argument("--rerankers", nargs="*", default=[], help="Try these on every way")
    parser.add_argument("--rewriter", help="Also try questions rewritten by this language model")
    parser.add_argument("--part", choices=["choose", "final"], default="choose")
    parser.add_argument("--questions", type=int, default=300)
    options = parser.parse_args()
    mlflow.set_experiment(options.experiment)

    documents = spark.table(f"{options.catalog}.gold.recall_documents").toPandas()
    choose, final = load_questions(spark, options.catalog, documents)
    print(f"{len(choose)} questions to choose, {len(final)} for the final test", flush=True)
    questions = {"choose": choose, "final": final}[options.part].head(options.questions)

    texts = {"own words": questions.question.tolist()}
    if options.rewriter:
        rewritten = rewrite(databricks_chat(options.rewriter), texts["own words"])
        texts["rewritten"] = rewritten
        texts["own words and rewritten"] = [
            f"{old} {new}" for old, new in zip(texts["own words"], rewritten, strict=True)
        ]
        print(texts["own words and rewritten"][:3])
    folder = f"/Volumes/{options.catalog}/ml/open_models"
    embedder = Embedder(options.model, folder)
    numbers = {name: embedder.questions(asked) for name, asked in texts.items()}

    rerankers = {None: None} | {name: Reranker(name, folder) for name in options.rerankers}

    client = AISearchClient(disable_notice=True)
    index = client.get_index(options.endpoint, f"{options.catalog}.gold.recalls_index")
    tried = {}
    with mlflow.start_run(run_name=f"search, {options.part}"):
        mlflow.log_params(
            {
                "questions": len(questions),
                "recalls": questions.answer.nunique(),
                "model": options.model,
            }
        )
        for words, way, reranker, know_vehicle in product(
            texts, options.ways, rerankers, (False, True)
        ):
            ranking = f"{way}, then {reranker.split('/')[1]}" if reranker else way
            name = f"{ranking} | {words} | {'vehicle known' if know_vehicle else 'words only'}"
            tried[name] = try_way(
                index,
                questions,
                texts[words],
                numbers[words],
                way,
                know_vehicle,
                rerankers[reranker],
            )
            result = judge(tried[name])
            print(name, {k: round(v, 3) for k, v in result.items()}, flush=True)
            with mlflow.start_run(run_name=name, nested=True):
                mlflow.log_params({"way": ranking, "words": words, "vehicle": know_vehicle})
                mlflow.log_metrics(result)

    for new, old in product(tried, tried):
        if new != old and new.split(" | ")[2] == old.split(" | ")[2]:
            low, high = gain(tried[new], tried[old], TOP[new.split(" | ")[2]])
            if low > 0:
                print(f"{new} is better than {old}: {low:+.3f} to {high:+.3f}")

    places = pd.concat(
        [t.assign(way=name, question=questions.question) for name, t in tried.items()]
    )
    table = f"{options.catalog}.gold.search_trials_{options.part}"
    frame = spark.createDataFrame(places)
    frame.write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(table)
    spark.sql(f"COMMENT ON TABLE {table} IS 'Where each way to search put the right recall'")


if __name__ == "__main__":
    main()
