import numpy as np
import pandas as pd

from search.documents import vehicle_word
from search.embed import as_questions, compare_with_all, embed
from search.judge import gain, judge
from search.open_models import copy_files
from search.questions import (
    make_questions,
    named_recalls,
    sample_with,
    split,
    without_the_answer,
    without_the_vehicle,
)
from search.rewrite import rewrite
from search.ways import CANDIDATES, WAYS, WHERE, find, try_way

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


def test_the_name_of_the_vehicle_can_be_hidden():
    text = "The 2014 Ford F-150 stalled at 50 MPH."
    assert without_the_vehicle(text, "2014_FORD_F_150") == "The   - stalled at 50 MPH."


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


def test_the_sample_contains_every_right_recall():
    documents = pd.DataFrame({"campaign": [str(n) for n in range(50)]})
    sample = sample_with(documents, pd.Series(["7", "7", "30"]), size=10)
    assert len(sample) == sample.campaign.nunique() == 10
    assert {"7", "30"} <= set(sample.campaign)


class FakeIndex:
    def __init__(self):
        self.calls = []

    def similarity_search(self, **call):
        self.calls.append(call)
        return {"result": {"data_array": [["20V111000", "hot", 0.9], ["21V473000", "loose", 0.8]]}}


def test_each_way_sends_words_or_meaning_or_both():
    index = FakeIndex()
    for way in WAYS:
        assert find(index, "loose wheels", [0.5], way) == ["20V111000", "21V473000"]
    sent = [("query_text" in call, "query_vector" in call) for call in index.calls]
    assert sent == [(True, False), (False, True), (True, True)]


def test_a_reranker_gets_more_texts_and_decides_the_order():
    def shortest_last(question, texts):
        return sorted(range(len(texts)), key=lambda row: -len(texts[row]))

    index = FakeIndex()
    found = find(index, "loose wheels", [0.5], "both", reranker=shortest_last, most=1)
    assert found == ["21V473000"] and index.calls[0]["num_results"] == CANDIDATES


QUESTIONS = pd.DataFrame({"vehicle": "V", "answer": ["21V473000", "19V000000"]})
PARTS = {"20V111000": {"ENGINE"}, "21V473000": {"SUSPENSION", "WHEELS"}, "19V000000": {"WHEELS"}}


def test_the_vehicle_becomes_a_filter():
    index = FakeIndex()
    for where in WHERE:
        try_way(index, QUESTIONS[:1], ["a"], [[1]], "both", where, PARTS)
    sent = [call["filters"] for call in index.calls]
    assert sent == [None, {"vehicles LIKE": "V"}, {"vehicles NOT LIKE": "V"}]


def test_every_way_reports_the_place_of_the_right_recall():
    for way in WAYS:
        tried = try_way(FakeIndex(), QUESTIONS, ["a", "b"], [[1], [2]], way, "anywhere", PARTS)
        assert tried.place.tolist() == [2, np.inf]
        assert judge(tried, "anywhere")["in_top_5"] == 0.5
        assert judge(tried, "anywhere")["mean_reciprocal_rank"] == 0.25


def test_among_other_vehicles_the_part_must_fit():
    tried = try_way(FakeIndex(), QUESTIONS, "ab", [[1], [2]], "both", "other vehicles", PARTS)
    assert tried.same_part.tolist() == [0.2, 0.2]
    assert "first" not in judge(tried, "other vehicles")


def test_exact_search_looks_only_at_the_allowed_texts():
    questions = np.array([[1.0, 0.0]])
    texts = np.array([[1.0, 0.0], [0.9, 0.1], [0.8, 0.2], [0.7, 0.3], [0.6, 0.4], [0.0, 1.0]])
    same = np.array([[False, True, True, False, False, True]])
    place, part = compare_with_all(questions, texts, np.array([1]), same | True, same)
    assert place.tolist() == [2] and part.tolist() == [0.4]
    allowed = np.array([[False, True, True, True, True, True]])
    place, part = compare_with_all(questions, texts, np.array([1]), allowed, same)
    assert place.tolist() == [1] and part.tolist() == [0.6]


def test_numbers_come_back_in_the_order_of_the_texts():
    class Lengths:
        def embed(self, texts, batch_size):
            assert texts == sorted(texts, key=len)
            return ([len(text), 1.0] for text in texts)

    numbers = embed(Lengths(), ["four", "a", "three"])
    assert np.allclose(numbers[:, 0] / numbers[:, 1], [4, 1, 5])
    assert np.allclose(np.linalg.norm(numbers, axis=1), 1)


def test_the_copy_of_a_model_holds_files_and_not_links(tmp_path):
    (tmp_path / "original.onnx").write_text("weights")
    (tmp_path / "cache" / "onnx").mkdir(parents=True)
    (tmp_path / "cache" / "onnx" / "model.onnx").symlink_to(tmp_path / "original.onnx")
    copy_files(tmp_path / "cache", tmp_path / "copy")
    copied = tmp_path / "copy" / "onnx" / "model.onnx"
    assert copied.read_text() == "weights" and not copied.is_symlink()


def test_only_some_models_need_an_instruction():
    assert as_questions("BAAI/bge-small-en-v1.5", ["why?"])[0].startswith("Represent this")
    assert as_questions("ibm-granite/granite-embedding-small-english-r2", ["why?"]) == ["why?"]


def test_questions_are_rewritten_in_order_and_kept_if_the_model_is_silent():
    def chat(prompt):
        return " A loose bolt can separate. " if "wobble" in prompt else ""

    questions = ["The wheels wobble.", "It stopped."]
    assert rewrite(chat, questions, pause=0) == ["A loose bolt can separate.", "It stopped."]


def test_a_gain_is_sure_only_when_it_happens_for_many_recalls():
    names = [str(n) for n in range(100)]
    bad = pd.DataFrame({"answer": names, "place": np.inf})
    good = bad.assign(place=[1.0] * 50 + [np.inf] * 50)
    low, high = gain(good, bad, "anywhere")
    assert 0.35 < low < 0.5 < high < 0.65
    assert gain(bad, bad, "this vehicle") == (0, 0)
