"""Runs in Databricks: tries each way to search on real questions with known answers."""

import argparse
from itertools import product

import mlflow
import pandas as pd
from databricks.ai_search.client import AISearchClient
from databricks.sdk.runtime import spark

from search.embed import Embedder
from search.judge import gain, judge
from search.questions import load_questions, without_the_vehicle
from search.rerank import Reranker
from search.rewrite import databricks_chat, rewrite
from search.ways import WAYS, WHERE, try_way


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--catalog", required=True)
    parser.add_argument("--endpoint", required=True)
    parser.add_argument("--experiment", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--ways", nargs="+", choices=WAYS, default=list(WAYS))
    parser.add_argument("--where", nargs="+", choices=WHERE, default=list(WHERE))
    parser.add_argument("--rerankers", nargs="*", default=[])
    parser.add_argument("--rerank-way", choices=WAYS, default="both")
    parser.add_argument("--rewriter", help="Also try questions rewritten by this language model")
    parser.add_argument("--hide-vehicle", action="store_true", help="Also try without its name")
    parser.add_argument("--words", nargs="+", help="Try only these versions of the question")
    parser.add_argument("--part", choices=["choose", "final"], default="choose")
    parser.add_argument("--questions", type=int, default=300)
    options = parser.parse_args()
    mlflow.set_experiment(options.experiment)

    documents = spark.table(f"{options.catalog}.gold.recall_documents").toPandas()
    choose, final = load_questions(spark, options.catalog, documents)
    print(f"{len(choose)} questions to choose, {len(final)} for the final test", flush=True)
    questions = {"choose": choose, "final": final}[options.part].head(options.questions)

    texts = {"own words": questions.question.tolist()}
    if options.hide_vehicle:
        pairs = zip(questions.question, questions.vehicle, strict=True)
        texts["vehicle hidden"] = [without_the_vehicle(*pair) for pair in pairs]
        print(texts["vehicle hidden"][:3])
    if options.rewriter:
        rewritten = rewrite(databricks_chat(options.rewriter), texts["own words"])
        texts["rewritten"] = rewritten
        texts["own words and rewritten"] = [
            f"{old} {new}" for old, new in zip(texts["own words"], rewritten, strict=True)
        ]
        print(texts["own words and rewritten"][:3])
    texts = {name: asked for name, asked in texts.items() if name in (options.words or texts)}
    parts = dict(zip(documents.campaign, documents.parts.str.split("; ").map(set), strict=True))
    folder = f"/Volumes/{options.catalog}/ml/open_models"
    embedder = Embedder(options.model, folder)
    numbers = {name: embedder.questions(asked) for name, asked in texts.items()}

    setups = [(way, way, None) for way in options.ways] + [
        (f"{options.rerank_way}, then {name.split('/')[1]}", options.rerank_way, name)
        for name in options.rerankers
    ]
    rerankers = {name: Reranker(name, folder) for name in options.rerankers}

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
        for where, words, (setup, way, reranker) in product(options.where, texts, setups):
            name = f"{where} | {setup} | {words}"
            tried[name] = try_way(
                index,
                questions,
                texts[words],
                numbers[words],
                way,
                where,
                parts,
                rerankers.get(reranker),
            )
            result = judge(tried[name], where)
            print(name, {k: round(v, 3) for k, v in result.items()}, flush=True)
            with mlflow.start_run(run_name=name, nested=True):
                mlflow.log_params({"way": setup, "words": words, "where": where})
                mlflow.log_metrics(result)
        places = pd.DataFrame({name: table.place for name, table in tried.items()})
        mlflow.log_table(places.assign(**texts, answer=questions.answer), "places.json")

    for new, old in product(tried, tried):
        where = new.split(" | ")[0]
        if new != old and old.startswith(where):
            low, high = gain(tried[new], tried[old], where)
            if low > 0:
                print(f"{new} is better than {old}: {low:+.3f} to {high:+.3f}")


if __name__ == "__main__":
    main()
