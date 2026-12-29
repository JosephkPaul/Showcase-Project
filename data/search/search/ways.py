"""The ways to search. Each one adds a single thing to the one before."""

import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd
from databricks.ai_search.reranker import DatabricksReranker

WAYS = {
    "keywords": {"query_type": "FULL_TEXT"},
    "meaning": {"query_type": "ANN"},
    "both": {"query_type": "HYBRID"},
    "both, reranked": {
        "query_type": "HYBRID",
        "reranker": DatabricksReranker(columns_to_rerank=["text"]),
    },
}


def only_this_vehicle(vehicle: str) -> dict:
    return {"vehicles LIKE": vehicle}


def find(
    index, question: str, numbers, way: str, vehicle: str | None = None, most: int = 10
) -> list[str]:
    """The numbers of the best recalls, best first. `numbers` is the meaning of the question."""
    asked = {}
    if way != "meaning":
        asked["query_text"] = question
    if way != "keywords":
        asked["query_vector"] = [float(n) for n in numbers]
    answer = index.similarity_search(
        columns=["campaign"],
        num_results=most,
        filters=only_this_vehicle(vehicle) if vehicle else None,
        disable_notice=True,
        **asked,
        **WAYS[way],
    )
    return [row[0] for row in answer["result"].get("data_array") or []]


def try_way(
    index, questions: pd.DataFrame, texts, numbers, way: str, know_vehicle: bool, at_once: int = 4
) -> pd.DataFrame:
    """The place of the right recall for each question, and how long each search took."""

    def one(question, text, its_numbers):
        begin = time.perf_counter()
        found = find(index, text, its_numbers, way, question.vehicle if know_vehicle else None)
        took = time.perf_counter() - begin
        return (found.index(question.answer) + 1 if question.answer in found else np.inf), took

    with ThreadPoolExecutor(at_once) as pool:
        places, times = zip(*pool.map(one, questions.itertuples(), texts, numbers), strict=True)
    return pd.DataFrame({"answer": questions.answer, "place": places, "seconds": times})
