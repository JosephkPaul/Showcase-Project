import numpy as np
import pandas as pd
import pytest

from detection.history import CELL, build_history
from detection.model import features
from detection.replay import candidates, evaluate, replay
from detection.scores import cautious_ratio, expected, fit_priors, surge

MONTHS = pd.period_range("2020-01", "2022-12", freq="M")


def tables(complaints, recalls=()):
    """Each complaint row: model, part, month number, how many."""
    monthly = pd.DataFrame(
        [
            ("MAKE", m, 2018, p, MONTHS[at].to_timestamp(), n, 0, 0, 0, 0)
            for m, p, at, n in complaints
        ],
        columns=[*CELL, "month", "complaints", "crashes", "fires", "injured", "deaths"],
    )
    first = pd.DataFrame(
        [("MAKE", m, 2018, p, MONTHS[at].to_timestamp()) for m, p, at in recalls],
        columns=[*CELL, "first_recall_date"],
    )
    return monthly, first


def steady(model, part, count=1):
    return [(model, part, at, count) for at in range(len(MONTHS))]


@pytest.fixture
def busy():
    complaints = [
        row
        for model in "ABCDEFGH"
        for part in ["ENGINE", "BRAKES", "SEATS"]
        for row in steady(model, part, 1 + (ord(model) + len(part)) % 3)
    ]
    complaints += [("A", "BRAKES", at, 9) for at in range(20, 36)]
    return tables(complaints, [("A", "BRAKES", 30), ("B", "SEATS", 5)])


def test_nothing_in_a_month_depends_on_later_months(busy):
    monthly, recalls = busy
    month = 24
    cut = MONTHS[month].to_timestamp()
    whole = build_history(monthly, recalls)
    # The same world, as it looked at the end of that month.
    past = build_history(monthly[monthly.month <= cut], recalls[recalls.first_recall_date <= cut])
    priors = fit_priors(whole, 12)
    pd.testing.assert_frame_equal(features(whole, month, priors), features(past, month, priors))
    assert (candidates(whole, month) == candidates(past, month)).all()


def test_a_recalled_part_is_no_longer_a_candidate(busy):
    history = build_history(*busy)
    recalled = (history.cells.model == "A") & (history.cells.component_group == "BRAKES")
    assert candidates(history, 29)[recalled].all()
    assert not candidates(history, 30)[recalled].any()


def test_expected_complaints_follow_the_mix_of_the_other_vehicles():
    # Half of all complaints are about brakes, so half of the complaints on each model should be.
    history = build_history(
        *tables(
            [("A", "BRAKES", 0, 30), ("A", "ENGINE", 0, 10), ("B", "BRAKES", 0, 10)]
            + [("B", "ENGINE", 0, 30)]
        )
    )
    assert expected(history, 0).tolist() == [20, 20, 20, 20]


def test_the_cautious_ratio_trusts_large_numbers_more():
    few, many = cautious_ratio(np.array([3, 300]), np.array([1, 100]), prior=(1, 1))
    assert few < many < 3


def test_a_jump_scores_higher_than_a_steady_stream():
    jump = steady("A", "BRAKES", 1) + [("A", "BRAKES", at, 9) for at in (21, 22, 23)]
    history = build_history(*tables(jump + steady("B", "BRAKES", 10)))
    score = surge(history, 23, prior=(1, 1))
    assert score[0] > 3 > score[1]


def test_replay_flags_each_part_once_and_counts_the_months_to_the_recall(busy):
    history = build_history(*busy)
    months = range(20, 28)
    alerts = replay(history, lambda h, m: h.window("complaints", m, 3), months, per_month=1)
    assert alerts.cell.is_unique
    first = alerts.iloc[0]
    assert history.cells.loc[first.cell, ["model", "component_group"]].tolist() == ["A", "BRAKES"]
    assert first.months_to_recall == 30 - 20

    result = evaluate(alerts, history, months)
    assert result["alerts"] == 8
    assert result["precision"] == 1 / 8


def test_unknown_parts_and_unknown_years_are_left_out():
    monthly, recalls = tables(steady("A", "BRAKES") + steady("A", "UNKNOWN OR OTHER"))
    monthly.loc[0, "model_year"] = None
    history = build_history(monthly, recalls)
    assert history.cells.component_group.tolist() == ["BRAKES"]
    assert history.counts["complaints"].sum() == len(MONTHS) - 1
