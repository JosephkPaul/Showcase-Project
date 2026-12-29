"""The ways to search."""

import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

# In use: "both", with a rewritten question and a filter, but without a reranker. See decision 14.
WAYS = {"keywords": "FULL_TEXT", "meaning": "ANN", "both": "HYBRID"}

# A reranker looks at this many texts. It needs almost 0.1 seconds for each of them.
CANDIDATES = 20

# An investigator asks: was this already recalled for this vehicle? And did other vehicles have a
# similar failure? "Anywhere" is what a search does when nobody tells it about the vehicle.
WHERE = {
    "anywhere": lambda vehicle: None,
    "this vehicle": lambda vehicle: {"vehicles LIKE": vehicle},
    "other vehicles": lambda vehicle: {"vehicles NOT LIKE": vehicle},
}


def find(
    index, question: str, numbers, way: str, filters: dict | None = None, reranker=None, most=10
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
        filters=filters,
        query_type=WAYS[way],
        disable_notice=True,
        **asked,
    )
    found = answer["result"].get("data_array") or []
    if reranker and found:
        found = [found[row] for row in reranker(question, [text for _, text, *_ in found])]
    return [campaign for campaign, *_ in found[:most]]


def try_way(
    index, questions: pd.DataFrame, texts, numbers, way: str, where: str, parts, reranker=None
) -> pd.DataFrame:
    """One row for each question: the place of the right recall, how many of the first five recalls
    are about the same part as the right one, and the seconds. `parts` has a set for each recall.
    """

    def one(question, text, its_numbers):
        begin = time.perf_counter()
        found = find(index, text, its_numbers, way, WHERE[where](question.vehicle), reranker)
        took = time.perf_counter() - begin
        place = found.index(question.answer) + 1 if question.answer in found else np.inf
        same_part = [bool(parts[recall] & parts[question.answer]) for recall in found[:5]]
        return place, sum(same_part) / 5, took

    # A reranker already uses the whole processor for one question.
    with ThreadPoolExecutor(1 if reranker else 4) as pool:
        rows = list(pool.map(one, questions.itertuples(), texts, numbers))
    return pd.DataFrame(rows, columns=["place", "same_part", "seconds"]).assign(
        answer=questions.answer
    )
