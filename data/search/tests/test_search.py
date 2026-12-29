import numpy as np
import pandas as pd

from search.documents import vehicle_word
from search.judge import gain, judge
from search.questions import make_questions, named_recalls, split, without_the_answer
from search.rewrite import rewrite
from search.ways import WAYS, find, try_way

STORY = (
    "The contact owns a 2011 Cadillac SRX. While driving at 60 MPH, the vehicle swayed abnormally "
    "and the rear wheels felt loose. The vehicle was not repaired. "
)
LINK = "The contact related the failure to NHTSA Campaign Number: 21V473000 (Suspension). "
DOCUMENTS = pd.DataFrame(
    {"campaign": ["21V473000"], "vehicles": ["2011_CADILLAC_SRX 2012_SAAB_9_4X"]}
)


def complaint(text, model="SRX", number="1"):
    return {
        "complaint_id": number,
        "received": "2024-05-01",
        "text": text,
        "make": "CADILLAC",
        "model": model,
        "model_year": 2011,
    }


def test_each_vehicle_is_one_word():
    assert vehicle_word(2014, "Ford", "F-150 ") == "2014_FORD_F_150"


def test_recall_numbers_are_read_in_every_spelling():
    assert named_recalls("recall 21V-473 and 21v473000") == {"21V473000"}
    assert named_recalls("the 5V battery") == set()


def test_the_question_does_not_give_the_answer_away():
    question = without_the_answer(STORY + LINK + "He was told about the recall. The end.")
    assert question == STORY + "The end."


def test_only_questions_with_one_sure_answer_are_used():
    rows = [
        complaint(STORY + LINK, number="good"),
        complaint(STORY + "It was hot. " + LINK + "See also 20V111000.", number="two recalls"),
        complaint(STORY + "It was cold. " + LINK, model="CTS", number="not covered"),
        complaint(LINK, number="no story"),
    ]
    questions = make_questions(pd.DataFrame(rows), DOCUMENTS)
    assert questions.complaint_id.tolist() == ["good"]
    assert questions.answer.tolist() == ["21V473000"]
    assert questions.vehicle.tolist() == ["2011_CADILLAC_SRX"]


def test_a_popular_recall_appears_only_a_few_times():
    rows = [complaint(f"{STORY} It was day {n}. {LINK}", number=str(n)) for n in range(9)]
    assert len(make_questions(pd.DataFrame(rows), DOCUMENTS, per_recall=2)) == 2


def test_the_final_questions_are_newer_and_about_other_recalls():
    questions = pd.DataFrame(
        {
            "received": pd.to_datetime(["2024-12-31", "2025-01-01", "2025-06-01"]),
            "answer": ["A", "A", "B"],
        }
    )
    choose, final = split(questions)
    assert choose.answer.tolist() == ["A"]
    assert final.answer.tolist() == ["B"]


class FakeIndex:
    def __init__(self):
        self.calls = []

    def similarity_search(self, **call):
        self.calls.append(call)
        return {"result": {"data_array": [["20V111000", 0.9], ["21V473000", 0.8]]}}


def test_the_vehicle_becomes_a_filter():
    index = FakeIndex()
    assert find(index, "loose wheels", "both", "2011_CADILLAC_SRX") == ["20V111000", "21V473000"]
    assert index.calls[0]["filters"] == {"vehicles LIKE": "2011_CADILLAC_SRX"}
    find(index, "loose wheels", "keywords")
    assert index.calls[1]["filters"] is None


def test_every_way_reports_the_place_of_the_right_recall():
    questions = pd.DataFrame(
        {"question": ["a", "b"], "vehicle": "V", "answer": ["21V473000", "19V000000"]}
    )
    for way in WAYS:
        tried = try_way(FakeIndex(), questions, way, know_vehicle=True)
        assert tried.place.tolist() == [2, np.inf]
        assert judge(tried)["in_top_5"] == 0.5
        assert judge(tried)["mean_reciprocal_rank"] == 0.25


def test_questions_are_rewritten_in_order_and_kept_if_the_model_is_silent():
    def chat(prompt):
        return " A loose bolt can separate. " if "wobble" in prompt else ""

    questions = ["The wheels wobble.", "It stopped."]
    assert rewrite(chat, questions) == ["A loose bolt can separate.", "It stopped."]


def test_a_gain_is_sure_only_when_it_happens_for_many_recalls():
    names = [str(n) for n in range(100)]
    bad = pd.DataFrame({"answer": names, "place": np.inf})
    good = bad.assign(place=[1.0] * 50 + [np.inf] * 50)
    low, high = gain(good, bad)
    assert 0.35 < low < 0.5 < high < 0.65
    assert gain(bad, bad) == (0, 0)
