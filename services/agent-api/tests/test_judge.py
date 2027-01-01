import asyncio

import pandas as pd
from fakes import COMPLAINTS, WARNING, ScriptedModel, a_case, a_proof
from langchain_core.runnables import RunnableLambda

from evaluation.judge import Verdict, compare_with_recalls, other_recall, proven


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


def proven_again(cases, proofs, refused=()):
    texts = {str(number): complaint["text"] for number, complaint in enumerate(COMPLAINTS, 1)}
    more = WARNING.model_dump() | {"texts": texts, "refused": list(refused)}
    rows = [case.model_dump() | more for case in cases]
    return asyncio.run(proven(ScriptedModel(proofs=proofs), pd.DataFrame(rows)))


def test_a_third_model_counts_claims_without_a_source_unless_the_person_sees_them_marked():
    guess, marked = "because of a bad sensor", "The engine may stall because of a bad sensor."
    cases = [a_case(), a_case(failure=marked), a_case(failure=marked, unsaid=[guess])]
    proofs = [a_proof(), a_proof(unsaid=[guess]), a_proof(unsaid=[guess])]
    assert proven_again(cases, proofs)["sentences_proven"] == 2 / 3


def test_a_third_model_also_looks_at_the_doubts_that_did_not_reach_the_person():
    worn, annoying = (
        {"reason": reason, "quotes": [a_case().evidence[0].model_dump()]}
        for reason in ("parts wear out", "annoying but not dangerous")
    )
    # It sees three doubts for each case: one that the person gets, and two that were refused.
    mixed = {"reason": "different failures mixed together", "quotes": worn["quotes"]}
    cases, refused = [a_case(doubts=[worn])] * 2, [annoying, mixed]
    result = proven_again(cases, [a_proof(shown=[1]), a_proof(shown=[2])], refused)
    assert result["doubts_confirmed"] == 1 / 2 and result["doubts_refused_rightly"] == 3 / 4
