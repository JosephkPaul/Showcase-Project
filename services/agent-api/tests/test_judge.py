import asyncio

import pandas as pd
from langchain_core.runnables import RunnableLambda

from evaluation.judge import Verdict, compare_with_recalls, other_recall


class WordJudge:
    """Says yes when both texts contain the same key word."""

    def with_structured_output(self, schema):
        def compare(question):
            report, recall = question.split("Early report:")[1].split("Recall notices")
            words = ["stall", "fire", "brake"]
            same = any(word in recall and word in report for word in words)
            return Verdict(why="", same=same)

        return RunnableLambda(compare)


def test_each_draft_is_also_compared_with_the_recall_of_another_maker():
    drafts = pd.DataFrame(
        {
            "make": ["FORD", "KIA", "FORD"],
            "part": ["ENGINE", "ENGINE", "BRAKES"],
            "failure": ["It may stall.", "A fire may start.", "Something fails."],
            "answer": ["The engine can stall.", "A fire is possible.", "The brake fails."],
        }
    )
    judged = asyncio.run(compare_with_recalls(WordJudge(), drafts)).sort_index()
    assert judged.same.to_list() == [True, True, False]
    assert not judged.luck.any()


def test_the_other_recall_is_about_the_same_part_but_from_another_maker():
    drafts = pd.DataFrame(
        {
            "make": ["FORD", "FORD", "KIA", "KIA"],
            "part": ["ENGINE", "ENGINE", "BRAKES", "ENGINE"],
            "answer": ["one", "one", "two", "three"],
        }
    )
    assert [other_recall(row, drafts) for row in drafts.itertuples()][0] == "three"
