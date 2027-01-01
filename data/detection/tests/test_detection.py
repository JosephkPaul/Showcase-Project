from datetime import date

import numpy as np
import pandas as pd
import pytest
from worlds import MONTHS, steady, tables

from detection.compare import interval, months_of, outcomes, promises, with_names
from detection.context import with_open_investigation, with_vehicles_built
from detection.flood import healthy, with_false_complaints
from detection.history import CELL, VEHICLE, build_history
from detection.model import examples, features, reasons, risk_model
from detection.published import COLUMNS, came_true, scorecard
from detection.replay import candidates, evaluate, pick, replay
from detection.scores import cautious_ratio, expected, fit_priors, surge
from detection.today import final_model, warnings, weights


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


@pytest.fixture
def two_years():
    """Model A has two model years. The older one gets fewer complaints, but a recall."""
    monthly, recalls = tables(
        steady("A", "BRAKES", 5) + steady("B", "BRAKES"), [("A", "BRAKES", 16)]
    )
    older = monthly[monthly.model == "A"].assign(model_year=2017, complaints=3)
    return build_history(pd.concat([monthly, older]), recalls.assign(model_year=2017))


def test_one_warning_covers_all_model_years_of_a_model(two_years):
    months = months_of(two_years, 2021)
    by_count = lambda h, m: h.window("complaints", m, 12)  # noqa: E731
    alerts = replay(two_years, by_count, months, per_month=2)
    named = with_names(alerts.assign(way="count"), two_years)
    assert named.model.tolist() == ["A", "B"]
    assert named.model_year[0] == 2018  # The most suspicious year leads,
    assert named.model_years[0] == [2017, 2018]
    assert named.months_to_recall[0] == 4  # and a recall of another year counts.
    assert named.way.tolist() == ["count", "count"] and named.score[0] == 12 * 5
    result = evaluate(alerts, two_years, months)
    assert (result["noticeable_recalls"], result["caught"]) == (1, 1)
    # A way that only warned about B missed this recall.
    other = alerts[alerts.index == 1].assign(way="other")
    rows = outcomes(pd.concat([alerts.assign(way="count"), other]).assign(year=2021), two_years)
    assert rows["right"].success.tolist() == [True, False, False]
    assert rows["caught"].success.tolist() == [True, False]


def test_a_much_older_car_of_the_same_name_gets_its_own_warning(two_years):
    cells = np.flatnonzero(candidates(two_years, 12))
    values = two_years.window("complaints", 12, 12)
    assert [len(covers) for _, covers in pick(two_years, cells, values, most=9)] == [2, 1]
    assert [len(covers) for _, covers in pick(two_years, cells, values, most=9, reach=0)] == [1] * 3
    # Model A of 2018 comes first here, then B. The older A belongs to the first warning.
    assert [cell for cell, _ in pick(two_years, cells, np.array([1, 3, 2]), most=9)] == [1, 2]


def test_a_car_three_years_older_belongs_to_the_same_warning_for_good():
    monthly, recalls = tables(steady("A", "BRAKES", 5))
    years = pd.concat([monthly.assign(model_year=year) for year in (2014, 2015, 2018)])
    history = build_history(years, recalls)
    newest_first = lambda h, m: h.cells.model_year  # noqa: E731
    alerts = replay(history, newest_first, range(12, 18), per_month=1)
    assert history.cells.model_year[alerts.cell].tolist() == [2018, 2014]
    alerts = replay(history, newest_first, range(12, 18), per_month=1, reach=0)
    assert history.cells.model_year[alerts.cell].tolist() == [2018, 2015, 2014]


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


def test_a_recall_twelve_months_later_still_counts():
    complaints = steady("TWELVE", "BRAKES") + steady("THIRTEEN", "BRAKES")
    history = build_history(
        *tables(complaints, [("TWELVE", "BRAKES", 27), ("THIRTEEN", "BRAKES", 28)])
    )
    rows, answers = examples(history, range(15, 16), fit_priors(history, 14))
    assert dict(zip(history.cells.model, answers, strict=True)) == {"TWELVE": 1, "THIRTEEN": 0}
    alerts = replay(history, lambda h, m: h.cells.index, range(15, 16), per_month=2)
    assert evaluate(alerts, history, range(12, 24))["precision"] == 0.5
    right = outcomes(alerts.assign(way="model", year=2021), history)["right"]
    assert sorted(right.success) == [False, True]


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
    number = np.arange(200)
    rows = pd.DataFrame(
        {
            "cell": np.tile(number, 2),
            "way": np.repeat(["model", "count"], 200),
            "success": np.concatenate([number % 2 == 1, number % 10 == 0]),
        }
    )
    low, high = interval(rows, history, "model", "count")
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


def test_the_final_model_learns_from_every_month_with_a_known_answer(two_years):
    model, _, rows, answers = final_model(two_years)
    # Of 36 months, the first 14 are needed for the past, and the last 12 for the answers. That
    # leaves ten months for two cars. The third one was recalled in the third of these months.
    assert (len(rows), answers.sum()) == (2 * 10 + 2, 2)
    strongest_first = weights(model)
    assert strongest_first.abs().is_monotonic_decreasing
    assert sorted(strongest_first) == sorted(model[-1].coef_[0])


def test_the_list_has_one_row_for_each_model_and_part(two_years):
    model, priors, _, _ = final_model(two_years)
    table = warnings(two_years, model, priors)
    assert sorted(table.model) == ["A", "B"]
    # The recalled year is no longer a candidate.
    assert table.model_years.tolist() == [[2018], [2018]]


@pytest.fixture
def listed():
    """Two warnings, each with 12 complaints in 12 months, but very different numbers of cars."""
    # The last month is not finished, and the other end of the year is over.
    outside = [("A", "BRAKES", 35, 50), ("A", "BRAKES", 22, 50)]
    history = build_history(*tables(steady("A", "BRAKES") + steady("B", "BRAKES") + outside))
    rows = [(1, "MAKE", "A", 2018, "BRAKES"), (2, "MAKE", "B", 2018, "BRAKES")]
    table = pd.DataFrame(rows, columns=["place", *CELL])
    return history, table.assign(model_years=[[2017, 2018], [2018]])


def test_a_warning_tells_how_many_vehicles_were_built(listed):
    history, table = listed
    until = date(2022, 6, 30)
    built = pd.DataFrame(
        [("MAKE", "A", 2018, 1_000, until, 6_000), ("MAKE", "C", 2018, 4_000, until, 6_000)],
        columns=[*VEHICLE, "built", "built_until", "year_total"],
    )
    result = with_vehicles_built(table, history, built)
    assert result.built[0] == 1_000 and result.built_until[0] == until
    # Nobody complains about the 5,000 others, and that makes 12 complaints look rarer.
    assert result.usual[0] == pytest.approx(12 / 6_000 * 10_000)
    assert result.loc[1, ["built", "usual"]].isna().all()


def test_a_warning_tells_that_the_agency_is_already_looking(listed):
    _, table = listed
    investigations = pd.DataFrame(
        [
            ("PE22001", "MAKE", "A", 2017, "BRAKES", date(2022, 1, 1), None, "An old one"),
            ("EA22002", "MAKE", "A", 2017, "BRAKES", date(2022, 5, 1), None, "Brakes fade"),
            ("PE22003", "MAKE", "A", 2018, "BRAKES", date(2022, 6, 1), date(2022, 7, 1), "Closed"),
            ("PE22004", "MAKE", "B", 2018, "SEATS", date(2022, 6, 1), None, "Another part"),
        ],
        columns=["number", *CELL, "opened_date", "closed_date", "subject"],
    )
    result = with_open_investigation(table, investigations)
    assert result.investigation.tolist() == ["EA22002", None]
    assert result.investigation_opened.tolist() == [date(2022, 5, 1), None]
    assert result.investigation_subject[0] == "Brakes fade"
    assert result.model_years.tolist() == table.model_years.tolist()


def test_false_complaints_change_only_the_attacked_part_in_this_month():
    history = build_history(*tables(steady("A", "ENGINE", 3) + [("A", "SEATS", 20, 1)]))
    [cell] = healthy(history, 20)  # Only the seats. The engine has many complaints already.
    assert healthy(history, 24).size == 0  # By then, the car is four years old.
    now = with_false_complaints(history, np.array([cell]), 20, 50)
    added = now.counts["complaints"] - history.counts["complaints"]
    assert added[cell, 20] == added.sum() == 50


def test_a_published_list_is_judged_by_the_recalls_that_came_later():
    november = date(2026, 11, 1)
    published = pd.DataFrame(
        [
            ("MAKE", "RIGHT", 2026, "ENGINE", [2025, 2026], november, 1, 0.5),
            ("MAKE", "LATE", 2026, "ENGINE", [2026], november, 2, 0.4),
            ("MAKE", "NEVER", 2026, "ENGINE", [2026], november, 3, 0.3),
        ],
        columns=COLUMNS,
    )
    # One model year is enough, and it must happen in the 12 months after November.
    dates = {("RIGHT", 2025): date(2027, 11, 30), ("LATE", 2026): date(2027, 12, 1)}
    recalls = pd.DataFrame(
        [("MAKE", model, year, "ENGINE", day) for (model, year), day in dates.items()],
        columns=[*CELL, "first_recall_date"],
    )
    [card] = scorecard(published, recalls).itertuples(index=False)
    assert tuple(card) == (november, 3, 1, date(2027, 12, 1))
    assert came_true(published, recalls).model.tolist() == ["RIGHT"]
    first_day = recalls.head(1).assign(first_recall_date=date(2026, 12, 1))
    assert came_true(published, first_day).model.tolist() == ["RIGHT"]
    # A second recall of the same warning changes nothing, and without any recall there is a zero.
    twice = pd.concat([recalls, recalls.head(1).assign(model_year=2026)])
    assert scorecard(published, twice).followed_by_recall.tolist() == [1]
    assert scorecard(published, recalls.iloc[1:]).followed_by_recall.tolist() == [0]


def test_promises_compare_what_was_said_with_what_happened():
    alerts = pd.DataFrame(
        {"cell": range(4), "way": "model", "score": [0.4, 0.4, 0.05, 0.05]}
    ).assign(months_to_recall=[12, np.inf, np.inf, np.inf])
    table = promises(alerts)
    assert table.warnings.tolist() == [2, 2]
    assert table.said.round(2).tolist() == [0.05, 0.4]
    assert table.happened.tolist() == [0, 0.5]
