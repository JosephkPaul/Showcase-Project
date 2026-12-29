"""The ways to search."""

import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

WAYS = {"keywords": "FULL_TEXT", "meaning": "ANN", "both": "HYBRID"}

# A reranker looks at this many texts. It needs almost 0.1 seconds for each of them.
CANDIDATES = 20


def only_this_vehicle(vehicle: str) -> dict:
    return {"vehicles LIKE": vehicle}


def find(
    index, question: str, numbers, way: str, vehicle: str | None = None, reranker=None, most=10
) -> list[str]:
    """The numbers of the best recalls, best first. `numbers` is the meaning of the question."""
    asked = {}
    if way != "meaning":
        asked["query_text"] = question
    if way != "keywords":
        asked["query_vector"] = [float(n) for n in numbers]
    answer = index.similarity_search(
        columns=["campaign", "text"],
        num_results=CANDIDATES if reranker else most,
        filters=only_this_vehicle(vehicle) if vehicle else None,
        query_type=WAYS[way],
        disable_notice=True,
        **asked,
    )
    found = answer["result"].get("data_array") or []
    if reranker and found:
        found = [found[row] for row in reranker(question, [text for _, text, *_ in found])]
    return [campaign for campaign, *_ in found[:most]]


def try_way(
    index, questions: pd.DataFrame, texts, numbers, way: str, know_vehicle: bool, reranker=None
) -> pd.DataFrame:
    """The place of the right recall for each question, and how long each search took."""

    def one(question, text, its_numbers):
        vehicle = question.vehicle if know_vehicle else None
        begin = time.perf_counter()
        found = find(index, text, its_numbers, way, vehicle, reranker)
        took = time.perf_counter() - begin
        return (found.index(question.answer) + 1 if question.answer in found else np.inf), took

    # A reranker already uses the whole processor for one question.
    with ThreadPoolExecutor(1 if reranker else 4) as pool:
        places, times = zip(*pool.map(one, questions.itertuples(), texts, numbers), strict=True)
    return pd.DataFrame({"answer": questions.answer, "place": places, "seconds": times})
