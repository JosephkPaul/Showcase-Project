"""Does each number that the model gets mean what its name says?"""

import numpy as np
import pandas as pd
import pytest
from worlds import COUNTS, MONTHS, steady, tables

from detection.history import CELL, build_history
from detection.model import NUMBERS, features, reasons, risk_model
from detection.replay import candidates
from detection.scores import Priors, expected, fit_prior, own_past

NOW = 30  # July 2022
PRIORS = Priors(mix=(1, 1), past=(1, 1))


def world(complaints, recalls=()):
    """Each row: make, model, year, part, month number, and the five counts."""
    rows = [(*cell, MONTHS[at].to_timestamp(), *counts) for *cell, at, counts in complaints]
    first = [(*cell, MONTHS[at].to_timestamp()) for *cell, at in recalls]
    # Other cars of another age, so that the history has all its months.
    rows += [("Z", "Z", 1990, "Z", month.to_timestamp(), 1, 0, 0, 0, 0) for month in MONTHS]
    return build_history(
        pd.DataFrame(rows, columns=[*CELL, "month", *COUNTS]),
        pd.DataFrame(first, columns=[*CELL, "first_recall_date"]),
    )


def only(number):
    return (number, 0, 0, 0, 0)


def place_of(history, *cell):
    return int(np.flatnonzero((history.cells[CELL] == list(cell)).all(axis=1))[0])


def test_each_number_counts_what_its_name_says():
    car = ("FORD", "F-150", 2018)
    history = world(
        [
            # The numbers double just outside of each window, so no window can be too long.
            (*car, "BRAKES", NOW, only(1)),
            (*car, "BRAKES", NOW - 1, only(2)),
            (*car, "BRAKES", NOW - 3, only(4)),
            (*car, "BRAKES", NOW - 11, (0, 1, 2, 3, 4)),
            (*car, "BRAKES", NOW - 12, (8, 9, 9, 9, 9)),
            (*car, "BRAKES", NOW - 24, only(16)),
            (*car, "BRAKES", NOW + 1, only(32)),
            # Other parts of this car. Nobody complained about the seats lately.
            (*car, "ENGINE", NOW - 20, only(1)),
            (*car, "SEATS", NOW - 24, only(1)),
            # The same part in other years,
            ("FORD", "F-150", 2017, "BRAKES", NOW, only(5)),
            ("FORD", "F-150", 2016, "BRAKES", NOW - 10, only(6)),
            # and in cars that are no other year of this one.
            ("FORD", "FOCUS", 2018, "BRAKES", NOW, only(50)),
            ("OTHER", "F-150", 2018, "BRAKES", NOW, only(70)),
            ("OTHER", "GOLF", 2018, "BRAKES", NOW, only(90)),
        ],
        [
            (*car, "ENGINE", NOW - 23),
            (*car, "SEATS", NOW - 24),  # More than two years ago.
            ("FORD", "F-150", 2017, "BRAKES", NOW),
            ("FORD", "F-150", 2016, "BRAKES", NOW + 1),  # Nobody knows it yet.
            ("OTHER", "GOLF", 2018, "BRAKES", NOW - 5),
        ],
    )
    numbers = features(history, NOW, PRIORS).loc[place_of(history, *car, "BRAKES")]
    assert numbers.drop(["expected", "cautious_ratio", "surge"]).to_dict() == {
        "last_month": 1,
        "last_3_months": 1 + 2,
        "last_12_months": 1 + 2 + 4,
        "last_24_months": 1 + 2 + 4 + 8,
        "crashes": 1,
        "fires": 2,
        "injured": 3,
        "deaths": 4,
        "age": 2022 - 2018,
        "other_years": 5 + 6,
        "other_years_recent": 5,
        "other_years_recalled": 1,
        # Recalled in two years, out of all with complaints. The 5 keeps small groups near zero.
        "vehicle_recalls": 1 / (2 + 5),
        "make_recalls": 2 / (5 + 5),
        "make_part_recalls": 1 / (4 + 5),
        "part_recalls": 2 / (6 + 5),
        "part": "BRAKES",
    }


def test_a_car_of_next_year_is_new_and_not_younger_than_that():
    history = world([("FORD", "F-150", 2023, "BRAKES", NOW, only(3))])
    row = place_of(history, "FORD", "F-150", 2023, "BRAKES")
    assert features(history, NOW, PRIORS).age[row] == 0


@pytest.mark.parametrize(
    ("age", "other_age", "together"),
    [(0, 2, True), (2, 3, False), (3, 6, True), (6, 7, False), (7, 11, True), (11, 12, False)],
)
def test_cars_are_compared_with_cars_of_their_age(age, other_age, together):
    history = world(
        [
            ("FORD", "A", 2022 - age, "BRAKES", NOW, only(10)),
            ("FORD", "B", 2022 - other_age, "BRAKES", NOW, only(10)),
            ("FORD", "B", 2022 - other_age, "ENGINE", NOW, only(10)),
        ]
    )
    # Alone in its age, every complaint should be about brakes. Together, 20 of 30.
    usual = expected(history, NOW)[place_of(history, "FORD", "A", 2022 - age, "BRAKES")]
    assert usual == pytest.approx(10 * 20 / 30 if together else 10)


def test_a_normal_three_months_come_from_the_year_before_them():
    counts = {NOW - 15: 100, NOW - 14: 3, NOW - 3: 4, NOW - 2: 1000, NOW: 1000}
    history = build_history(*tables([("A", "BRAKES", at, n) for at, n in counts.items()]))
    assert own_past(history, history.months.size - 1).tolist() == [(3 + 4 + 0.5) / 4]


def test_the_prior_finds_out_how_much_the_cars_differ():
    rng = np.random.default_rng(0)
    usual = rng.uniform(1, 20, 20_000)
    happened = rng.poisson(usual * rng.gamma(shape=2, scale=1 / 4, size=usual.size))
    assert fit_prior(happened, usual) == pytest.approx((2, 4), rel=0.05)


def test_three_complaints_in_a_year_are_enough_to_look_at_a_part():
    complaints = steady("LONG AGO", "BRAKES", 0) + [
        ("THREE", "BRAKES", NOW - 11, 3),
        ("TWO", "BRAKES", NOW - 11, 2),
        ("TWO", "BRAKES", NOW - 12, 9),
    ]
    history = build_history(*tables(complaints))
    assert history.cells.model[candidates(history, NOW)].tolist() == ["THREE"]


@pytest.fixture
def model():
    """A model that we can read: fires count most, and every other number that is not zero less."""
    rng = np.random.default_rng(0)
    rows = pd.DataFrame(rng.integers(0, 9, (200, len(NUMBERS))), columns=list(NUMBERS))
    model = risk_model().fit(rows.assign(part="BRAKES"), rng.random(200) > 0.5)
    model[-1].coef_[:] = 0
    for name, weight in {"crashes": 1, "fires": 3, "deaths": 2, "injured": 0.5, "age": -4}.items():
        model[-1].coef_[0][list(NUMBERS).index(name)] = weight
    return model


def test_the_reasons_are_the_numbers_that_raised_the_chance_the_most(model):
    high, low = [dict.fromkeys(NUMBERS, value) for value in (20, 0)]
    only_crashes = low | {"crashes": 20, "age": 4}
    rows = pd.DataFrame([high, only_crashes]).assign(part="BRAKES")
    assert reasons(model, rows) == [
        ["reported fires", "reported deaths", "reported crashes"],
        ["reported crashes"],
    ]


def test_a_part_with_a_new_name_does_not_stop_the_model(model):
    row = pd.DataFrame([dict.fromkeys(NUMBERS, 1)]).assign(part="SOMETHING NEW")
    assert 0 < model.predict_proba(row)[0, 1] < 1


def test_only_the_simpler_model_does_not_care_which_part_it_is():
    rng = np.random.default_rng(0)
    rows = pd.DataFrame(rng.integers(0, 9, (200, len(NUMBERS))), columns=list(NUMBERS))
    rows["part"] = np.repeat(["AIR BAGS", "BRAKES"], 100)
    recalled = rng.random(200) < np.repeat([0.8, 0.2], 100)
    same = pd.DataFrame([dict.fromkeys(NUMBERS, 1)] * 2).assign(part=["AIR BAGS", "BRAKES"])
    bags, brakes = risk_model().fit(rows, recalled).predict_proba(same)[:, 1]
    assert bags > brakes
    bags, brakes = risk_model(weigh_parts=False).fit(rows, recalled).predict_proba(same)[:, 1]
    assert bags == brakes
