import asyncio

import pandas as pd
from langchain_core.runnables import RunnableLambda

from evaluation.judge import Verdict, compare_with_recalls


class WordJudge:
    """Says yes when both texts contain the same key word."""

    def with_structured_output(self, schema):
        def compare(question):
            report, recall = question.split("Early report:")[1].split("Recall notices")
            words = ["stall", "fire", "brake"]
            same = any(word in recall and word in report for word in words)
            return Verdict(why="", same=same)

        return RunnableLambda(compare)


def test_each_draft_is_also_compared_with_the_recall_of_another_vehicle():
    drafts = pd.DataFrame(
        {
            "part": ["ENGINE", "ENGINE", "BRAKES"],
            "failure": ["It may stall.", "A fire may start.", "Something fails."],
            "answer": ["The engine can stall.", "A fire is possible.", "The brake fails."],
        }
    )
    judged = asyncio.run(compare_with_recalls(WordJudge(), drafts)).sort_index()
    assert judged.same.to_list() == [True, True, False]
    assert not judged.luck.any()
