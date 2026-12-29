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


def find(index, question: str, way: str, vehicle: str | None = None, most: int = 10) -> list[str]:
    """The numbers of the best recalls, best first."""
    answer = index.similarity_search(
        query_text=question,
        columns=["campaign"],
        num_results=most,
        filters=only_this_vehicle(vehicle) if vehicle else None,
        disable_notice=True,
        **WAYS[way],
    )
    return [row[0] for row in answer["result"].get("data_array") or []]


def try_way(
    index,
    questions: pd.DataFrame,
    way: str,
    know_vehicle: bool,
    words: str = "question",
    at_once: int = 4,
) -> pd.DataFrame:
    """The place of the right recall for each question, and how long each search took.

    `words` names the column to search with: the driver's own words or a rewritten version.
    """

    def one(row):
        begin = time.perf_counter()
        found = find(index, getattr(row, words), way, row.vehicle if know_vehicle else None)
        took = time.perf_counter() - begin
        return (found.index(row.answer) + 1 if row.answer in found else np.inf), took

    with ThreadPoolExecutor(at_once) as pool:
        places, times = zip(*pool.map(one, questions.itertuples()), strict=True)
    return pd.DataFrame({"answer": questions.answer, "place": places, "seconds": times})
