import pandas as pd
import pytest

from evaluation.cases import mixed
from evaluation.scores import difference, separation


def test_separation_is_one_for_perfect_order_and_half_for_ties():
    assert separation([90, 80, 10], [True, True, False]) == 1
    assert separation([5, 5, 5], [True, False, False]) == 0.5
    assert separation([10, 90], [True, False]) == 0


def test_the_difference_is_clear_when_one_way_knows_and_the_other_guesses():
    recalled = [True, False] * 60
    knows = pd.DataFrame({"chance": [80 if r else 20 for r in recalled], "recalled": recalled})
    guesses = pd.DataFrame({"chance": [n % 7 for n in range(120)], "recalled": recalled})
    low, high = difference(knows, guesses, rounds=200)
    assert 0.3 < low < high < 0.7


@pytest.mark.parametrize("with_recall", [100, 10])
def test_the_mix_holds_as_many_recalls_as_wanted_or_as_there_are(with_recall):
    cases = pd.DataFrame({"recalled": [True] * with_recall + [False] * 200})
    chosen = mixed(cases, 100)
    assert (len(chosen), chosen.recalled.sum()) == (100, min(with_recall, 40))
