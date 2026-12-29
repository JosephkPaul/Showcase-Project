import asyncio

import pandas as pd
from langchain_core.runnables import RunnableLambda

from evaluation.judge import Verdict, named_the_failure


class WordJudge:
    """Says yes when both texts contain the same key word."""

    def with_structured_output(self, schema):
        def compare(question):
            recall, report = question.split("Early report:")
            words = ["stall", "fire", "brake"]
            same = any(word in recall and word in report for word in words)
            return Verdict(why="", same=same)

        return RunnableLambda(compare)


def test_only_warnings_with_a_recall_are_judged_and_luck_is_measured():
    results = pd.DataFrame(
        {
            "error": [None, None, None, "TimeoutError"],
            "part": ["ENGINE", "ENGINE", "BRAKES", "BRAKES"],
            "failure": ["It may stall.", "A fire may start.", "Something fails.", None],
            "answer": ["The engine can stall.", "A fire is possible.", "The brake fails.", "x"],
        }
    )
    same, luck = asyncio.run(named_the_failure(WordJudge(), results))
    assert same.to_dict() == {0: True, 1: True, 2: False} and luck == 0
