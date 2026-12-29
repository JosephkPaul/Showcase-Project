import numpy as np
import pandas as pd
import pytest

from detection.compare import interval, months_of, promises, with_names
from detection.history import CELL, build_history
from detection.model import examples, features, reasons, risk_model
from detection.replay import candidates, evaluate, replay
from detection.scores import cautious_ratio, expected, fit_priors, surge
from detection.today import final_model, warnings, weights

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


def test_the_model_learns_that_a_surge_comes_before_a_recall():
    rng = np.random.default_rng(0)
    complaints, recalls = [], []
    for number in range(120):
        model = f"M{number}"
        complaints += [(model, "BRAKES", at, 1 + rng.poisson(1)) for at in range(len(MONTHS))]
        complaints += steady(model, "SEATS")
        if number % 4 == 0:
            recall = int(rng.integers(18, 34))
            complaints += [(model, "BRAKES", at, 15) for at in range(recall - 6, recall)]
            recalls.append((model, "BRAKES", recall))
    history = build_history(*tables(complaints, recalls))
    priors = fit_priors(history, 23)
    rows, answers = examples(history, range(14, 24), priors)
    model = risk_model().fit(rows, answers)
    now = rows.assign(chance=model.predict_proba(rows)[:, 1], answer=answers)
    assert now[now.answer].chance.mean() > 3 * now[~now.answer].chance.mean()
    top = now.nlargest(1, "chance")
    assert any("complaints" in reason or "jump" in reason for reason in reasons(model, top)[0])


def test_each_year_is_judged_only_by_what_was_learned_before_it(busy):
    history = build_history(*busy)
    assert months_of(history, 2021) == range(12, 24)
    # The last answers need a year to become complete.
    assert months_of(history, 2022) == range(24, 24)


def test_saved_alerts_name_the_vehicle_and_leave_a_missing_recall_empty(busy):
    history = build_history(*busy)
    by_count = lambda h, m: h.window("complaints", m, 12)  # noqa: E731
    alerts = replay(history, by_count, range(24, 26), per_month=2).assign(way="count")
    named = with_names(alerts, history)
    assert named.iloc[0][["model", "component_group"]].tolist() == ["A", "BRAKES"]
    assert str(named.month[0]) == "2022-01-01"
    assert named.months_to_recall[0] == 6
    assert named.months_to_recall[1:].isna().all()


def test_the_interval_is_narrow_and_positive_for_a_clear_winner():
    cells = [row for n in range(200) for row in steady(f"M{n}", "BRAKES")]
    history = build_history(*tables(cells))
    alerts = pd.DataFrame(
        {
            "cell": np.tile(np.arange(200), 2),
            "way": np.repeat(["model", "count"], 200),
            "months_to_recall": np.concatenate(
                [np.where(np.arange(200) % 2, 3, np.inf), np.where(np.arange(200) % 10, np.inf, 3)]
            ),
        }
    )
    low, high = interval(alerts, history, "model", "count")
    assert 0.25 < low < 0.4 < high < 0.55


def test_the_final_model_lists_open_parts_with_reasons(busy):
    history = build_history(*busy)
    model, priors, _, _ = final_model(history)
    table = warnings(history, model, priors)
    assert ("A", "BRAKES") not in set(zip(table.model, table.component_group, strict=True))
    assert table.score.is_monotonic_decreasing and table.place.tolist()[0] == 1
    assert set(table.model_year.map(str)) == {"2018"}
    assert table.reasons.map(lambda why: isinstance(why, list) and len(why) <= 3).all()
    assert table.month.unique().tolist() == [MONTHS[-2].to_timestamp().date()]
    assert {"last_12_months", "BRAKES"} <= {
        name.removeprefix("part_") for name in weights(model).index
    }


def test_promises_compare_what_was_said_with_what_happened():
    alerts = pd.DataFrame(
        {"cell": range(4), "way": "model", "score": [0.4, 0.4, 0.05, 0.05]}
    ).assign(months_to_recall=[3, np.inf, np.inf, np.inf])
    table = promises(alerts)
    assert table.said.round(2).tolist() == [0.05, 0.4]
    assert table.happened.tolist() == [0, 0.5]
