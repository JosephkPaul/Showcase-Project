"""Is the comparison of the ways to rank fair, and does nobody look into the future?"""

import numpy as np
import pandas as pd
import pytest
from worlds import steady, tables

from detection.compare import (
    compare,
    grown_old,
    interval,
    months_of,
    outcomes,
    summarize,
    ways_to_rank,
)
from detection.errors import overlooked, results_by, results_by_year
from detection.flood import NUMBERS, fooled
from detection.history import build_history
from detection.replay import evaluate, replay

SIX_YEARS = pd.period_range("2017-01", "2022-12", freq="M")
JANUARY_2021 = 48


@pytest.fixture(scope="module")
def world():
    """80 models with two parts. Before each recall of the brakes, the complaints jump."""
    rng = np.random.default_rng(0)
    complaints, recalls = [], []
    for number in range(80):
        model = f"M{number}"
        for at in range(len(SIX_YEARS)):
            complaints += [(model, "BRAKES", at, rng.poisson(2)), (model, "SEATS", at, at % 4 == 0)]
        if number % 2 == 0:
            # The first recall is in May 2018. One is in January 2021, the next one a month later.
            recall = 16 + number // 2
            complaints += [(model, "BRAKES", at, 12) for at in range(recall - 4, recall)]
            recalls.append((model, "BRAKES", recall))
    return tables(complaints, recalls, SIX_YEARS)


def test_no_way_to_rank_learns_from_what_came_later(world):
    monthly, recalls = world
    last = SIX_YEARS[JANUARY_2021 - 1].to_timestamp()
    whole = build_history(monthly, recalls)
    # The same world as it looked at the end of December 2020.
    past = build_history(monthly[monthly.month <= last], recalls[recalls.first_recall_date <= last])
    then = ways_to_rank(past, JANUARY_2021)
    for way, score in ways_to_rank(whole, JANUARY_2021).items():
        now = score(whole, JANUARY_2021 - 1)
        np.testing.assert_allclose(now, then[way](past, JANUARY_2021 - 1), err_msg=way)


def test_the_simple_ways_count_complaints(world):
    history = build_history(*world)
    ways = ways_to_rank(history, JANUARY_2021)
    last_year = history.counts["complaints"][:, JANUARY_2021 - 12 : JANUARY_2021]
    assert (ways["count"](history, JANUARY_2021 - 1) == last_year.sum(axis=1)).all()
    # The last three months, as if the whole year went on like that, against the real year.
    growth = last_year[:, -3:].sum(axis=1) * 4 - last_year.sum(axis=1)
    assert (ways["growth"](history, JANUARY_2021 - 1) == growth).all()


def test_every_way_gets_the_same_months_and_the_same_number_of_warnings(world):
    history = build_history(*world)
    alerts = compare(history, [2020, 2021], per_month=2)
    assert (alerts.groupby(["way", "year", "month"]).size() == 2).all()
    results = summarize(alerts, history).set_index(["way", "year"])
    assert sorted(results.index.unique("way")) == [
        *["chance", "count", "growth", "model", "ratio", "simpler", "surge", "trees"]
    ]
    assert results.alerts.unique().tolist() == [2 * 12]
    # A jump comes before every recall here, so whoever looks for jumps must win.
    right = results.precision.groupby("way").mean()
    for way in ("growth", "surge", "trees", "simpler", "model"):
        assert right[way] > 2 * right["chance"], way


def test_an_old_model_knows_nothing_of_the_years_after_it(world):
    monthly, recalls = world
    history = build_history(monthly, recalls)
    alerts = grown_old(history, [2021], [0, 1], per_month=2)
    young, old = (rows.reset_index(drop=True) for _, rows in alerts.groupby("way"))
    today = compare(history, [2021], per_month=2)
    same = ["cell", "month", "score"]
    pd.testing.assert_frame_equal(
        young[same], today[today.way == "model"][same].reset_index(drop=True)
    )
    # It learned when the year 2020 had not begun, and ranks with the numbers of 2021.
    last = SIX_YEARS[JANUARY_2021 - 13].to_timestamp()
    past = build_history(monthly[monthly.month <= last], recalls[recalls.first_recall_date <= last])
    score = ways_to_rank(past, JANUARY_2021 - 12)["model"]
    expected = replay(history, score, months_of(history, 2021), per_month=2)
    pd.testing.assert_frame_equal(old[same], expected[same])


def test_each_make_gets_its_own_result(world):
    def with_makes(rows):
        return rows.assign(make=np.where(rows.model.str[1:].astype(int) % 2, "ODD", "EVEN"))

    history = build_history(*map(with_makes, world))
    table = results_by("make", compare(history, [2021], per_month=4), history)
    # Only the even ones are ever recalled, seven of them in this year.
    assert table["right"]["size"].sum() == 48
    assert table["right"]["mean"]["ODD"] == 0 < table["right"]["mean"]["EVEN"]
    assert table["caught"]["size"].dropna().to_dict() == {"EVEN": 7}
    # With 37 warnings, the lead over the others is real. Eleven warnings are too few to say so.
    lead = table["right, against the others"]
    assert 0 < lead.low["EVEN"] < lead.high["EVEN"] and np.isnan(lead.low["ODD"])


def test_each_year_shows_its_largest_parts():
    parts = ["AIR BAGS"] * 3 + ["BRAKES"] * 2 + ["SEATS", "TIRES"]
    history = build_history(*tables([row for part in parts for row in steady("A", part)]))
    place = history.cells.reset_index().set_index("component_group")["index"]
    alerts = pd.DataFrame(
        {
            "cell": place[parts].to_numpy(),
            "year": [2020, 2020, 2021, 2020, 2021, 2021, 2021],
            "months_to_recall": [1, 13, 12, np.inf, 3, np.inf, 2],
            "way": "model",
        }
    )
    table = results_by_year(pd.concat([alerts, alerts.assign(way="count")]), history, most=2)
    assert table["size"].fillna(0).loc[2020].to_dict() == {"AIR BAGS": 2, "BRAKES": 1, "others": 0}
    assert table["size"].loc[2021].to_dict() == {"AIR BAGS": 1, "BRAKES": 1, "others": 2}
    # A recall after 13 months came too late.
    assert table["mean"].loc[2020, ["AIR BAGS", "BRAKES"]].tolist() == [0.5, 0]
    assert table["mean"].loc[2021].tolist() == [1, 1, 0.5]


def test_a_year_ends_when_its_answers_end(world):
    history = build_history(*world)
    assert months_of(history, 2018) == range(12, 24)
    assert months_of(history, 2021) == range(48, 60)
    assert months_of(history, 2022) == range(60, 60)


def test_false_complaints_put_a_healthy_part_on_the_list(world):
    shares = fooled(build_history(*world), 2021)
    assert shares.index.tolist() == list(NUMBERS)
    # Each more false complaints, each more healthy parts on the list.
    assert (shares.diff().dropna() >= 0).all(axis=None)
    assert shares.model[5] == 0 and (shares.loc[100] == 1).all()


def test_who_wins_is_less_sure_when_parts_of_one_car_are_recalled_together():
    """The same 200 successes and failures, once from 200 cars and once from 20."""
    number = np.arange(200)
    rows = pd.DataFrame(
        {
            "cell": np.tile(number, 2),
            "way": np.repeat(["model", "count"], 200),
            "success": np.tile(number // 10 % 2 == 0, 2) & np.repeat([True, False], 200),
        }
    )
    alone = [row for n in number for row in steady(f"M{n:03}", "BRAKES")]
    ten_parts = [row for n in number for row in steady(f"M{n // 10:02}", f"PART {n % 10}")]
    half_widths = []
    for cells in (alone, ten_parts):
        low, high = interval(rows, build_history(*tables(cells)), "model", "count")
        assert (low + high) / 2 == pytest.approx(0.5, abs=0.02)
        half_widths.append((high - low) / 2)
    # The textbook: 1.96 standard errors of a share of one half.
    assert half_widths[0] == pytest.approx(1.96 * (0.25 / 200) ** 0.5, rel=0.1)
    assert half_widths[1] == pytest.approx(1.96 * (0.25 / 20) ** 0.5, rel=0.15)


def test_two_cars_are_too_few_to_say_who_is_better():
    """One car was always right, and the other one never. Ten warnings each change nothing."""
    cells = [(f"{car} {n}", car, n) for car in ("GOOD", "BAD") for n in range(10)]
    complaints = [row for _, car, n in cells for row in steady(car, f"PART {n}")]
    history = build_history(*tables([*complaints, *steady("OTHER", "BRAKES")]))
    rows = history.cells.reset_index(names="cell").assign(
        way=lambda table: np.where(table.model == "OTHER", "count", "model"),
        success=lambda table: table.model != "BAD",
    )
    low, high = interval(rows, history, "model", "count")
    assert (low, high) == (-1, 0)


def five(model, recall, before=5):
    """Five complaints in the month before the recall."""
    return [(model, "BRAKES", recall - 1, before)], (model, "BRAKES", recall)


def test_only_a_recall_with_five_complaints_before_it_could_be_noticed():
    year = range(12, 24)
    parts = {
        "TOO EARLY": five("TOO EARLY", 12),
        "CAUGHT": five("CAUGHT", 20),
        "MISSED": five("MISSED", 24),
        "TOO LATE": five("TOO LATE", 25),
        "TOO QUIET": five("TOO QUIET", 20, before=4),
    }
    complaints = [row for rows, _ in parts.values() for row in rows]
    # Complaints in the month of the recall came too late to warn anybody.
    complaints += [("TOO QUIET", "BRAKES", 20, 9)] + steady("Z", "SEATS", 0)
    history = build_history(*tables(complaints, [recall for _, recall in parts.values()]))
    alerts = replay(history, lambda h, m: h.cells.model == "CAUGHT", range(19, 20), per_month=1)
    result = evaluate(alerts, history, year)
    assert (result["noticeable_recalls"], result["caught"]) == (2, 0.5)
    assert (result["median_lead_months"], result["repeated"]) == (1, 0)
    rows = outcomes(alerts.assign(way="model", year=2021), history)
    assert rows["caught"].way.unique().tolist() == ["model"]


def test_every_overlooked_recall_gets_its_reason():
    """The year is 2021, so the months 12 to 23."""
    parts = {
        "CAUGHT": five("CAUGHT", 20),
        "EARLIER": five("EARLIER", 14),
        "OTHER PART": five("OTHER PART", 20),
        "WORSE": five("WORSE", 20),
        # Nobody complained in the twelve months before a month in which we could have warned.
        "QUIET": ([("QUIET", "BRAKES", 0, 5)], ("QUIET", "BRAKES", 24)),
    }
    complaints = [row for rows, _ in parts.values() for row in rows]
    complaints += steady("OTHER PART", "SEATS")
    history = build_history(*tables(complaints, [recall for _, recall in parts.values()]))

    def warning(model, part, month):
        names = history.cells
        cell = names.index[(names.model == model) & (names.component_group == part)][0]
        later = history.recall[cell] - month
        return {"cell": cell, "month": month, "covers": [cell], "months_to_recall": later}

    warnings = [
        warning("EARLIER", "BRAKES", 10) | {"year": 2020},
        warning("CAUGHT", "BRAKES", 19) | {"year": 2021},
        warning("OTHER PART", "SEATS", 12) | {"year": 2021},
    ]
    missed = overlooked(pd.DataFrame(warnings).assign(way="model"), history)
    assert missed.set_index("model").why.to_dict() == {
        "EARLIER": "warned in the year before",
        "OTHER PART": "warned about another part",
        "QUIET": "hardly any complaints lately",
        "WORSE": "other cars looked worse",
    }
    assert missed.set_index("model").warned["OTHER PART"] == ["SEATS"]
    assert missed.complaints.tolist() == [5] * 4
