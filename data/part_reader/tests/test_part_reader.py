from pathlib import Path

import mlflow
import numpy as np
import pandas as pd
import pytest

import part_reader
from part_reader.answer import PartReader
from part_reader.examples import one_known_part, split_by_time
from part_reader.judge import judge
from part_reader.words import word_model


def complaints(rows):
    return pd.DataFrame(rows, columns=["complaint_id", "received", "text", "parts"])


def test_only_complaints_with_one_known_part_become_examples():
    examples = one_known_part(
        complaints(
            [
                (1, "2020-01-01", "brakes failed", ["SERVICE BRAKES"]),
                (2, "2020-01-01", "it stalled and lost steering", ["ENGINE", "STEERING"]),
                (3, "2020-01-01", "something is wrong", ["UNKNOWN OR OTHER"]),
                (4, "2020-01-01", "hitch fell off", ["TRAILER HITCHES"]),
                (5, "2020-01-02", "brakes squeal", ["SERVICE BRAKES"]),
            ]
        ),
        minimum=2,
    )
    assert examples.complaint_id.tolist() == [1, 5]
    assert set(examples.part) == {"SERVICE BRAKES"}


def test_a_text_that_was_seen_in_training_is_not_used_to_judge():
    train, choose, test = split_by_time(
        complaints(
            [
                (1, "2023-06-01", "The brakes failed!", ["SERVICE BRAKES"]),
                (2, "2024-02-01", "the BRAKES failed 2", ["SERVICE BRAKES"]),
                (3, "2024-03-01", "engine stalled", ["ENGINE"]),
                (4, "2025-03-01", "engine stalled.", ["ENGINE"]),
                (5, "2025-04-01", "seat belt stuck", ["SEAT BELTS"]),
            ]
        ),
        choose_from="2024-01-01",
        test_from="2025-01-01",
    )
    assert [part.complaint_id.tolist() for part in (train, choose, test)] == [[1], [3], [5]]


def test_the_word_model_learns_which_words_belong_to_a_part():
    texts = ["the brake pedal went to the floor", "engine stalled on the highway"] * 20
    model = word_model().fit(texts, ["SERVICE BRAKES", "ENGINE"] * 20)
    assert model.predict(["pedal went to the floor"]) == ["SERVICE BRAKES"]


def test_judge_counts_right_answers_near_misses_and_sure_answers():
    classes = np.array(["A", "B", "C", "D"])
    chances = np.array([[0.9, 0.1, 0, 0], [0.4, 0.3, 0.2, 0.1], [0.1, 0.2, 0.3, 0.4]])
    scores = judge(chances, classes, ["A", "B", "A"])
    assert scores["accuracy"] == pytest.approx(1 / 3)
    assert scores["in_top_3"] == pytest.approx(2 / 3)
    assert scores["share_sure"] == pytest.approx(1 / 3)
    assert scores["accuracy_when_sure"] == 1


def test_the_saved_model_answers_with_a_part_and_how_sure_it_is(tmp_path):
    texts = ["the brake pedal went to the floor", "engine stalled", "seat belt is stuck"] * 20
    model = word_model().fit(texts, ["SERVICE BRAKES", "ENGINE", "SEAT BELTS"] * 20)
    code = str(Path(part_reader.__file__).parent)
    mlflow.pyfunc.save_model(tmp_path / "m", python_model=PartReader(model), code_paths=[code])
    loaded = mlflow.pyfunc.load_model(str(tmp_path / "m"))
    answer = loaded.predict(pd.DataFrame({"text": ["the pedal went to the floor"]})).iloc[0]
    assert answer.part == "SERVICE BRAKES"
    assert 0.5 < answer.chance <= 1
    assert {answer.second, answer.third} == {"ENGINE", "SEAT BELTS"}
