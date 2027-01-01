import json

from evaluation.claims import LABELED, examples, judged, summary
from investigate.checks import plain


def test_the_labeled_examples_say_what_they_claim():
    for group in json.loads(LABELED.read_text()):
        for sentence in group["sentences"]:
            assert sentence["invented"] in sentence["failure"]
            assert all(words in sentence["failure"] for words in sentence.get("open", []))
        for doubt in group["doubts"]:
            assert plain(doubt["words"]) in plain(group["complaints"][doubt["complaint_id"]])


def test_a_model_that_agrees_with_everything_finds_nothing():
    results = summary([judged(example, example["case"]) for example in examples()])
    assert results == {
        "invented_claims_found": 0,
        "true_claims_marked": 0,
        "true_doubts_kept": 1,
        "guesses_kept": 1,
    }


def test_the_right_marks_count_and_all_others_are_mistakes():
    example = next(one for one in examples() if one["invented"])
    right = example["case"].model_copy(update={"unsaid": [example["invented"]]})
    wrong = example["case"].model_copy(update={"unsaid": ["The interior door handle"]})
    assert (judged(example, right)["found"], judged(example, right)["wrong"]) == (True, False)
    assert (judged(example, wrong)["found"], judged(example, wrong)["wrong"]) == (False, True)
