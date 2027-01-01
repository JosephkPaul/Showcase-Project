"""Small invented worlds for the tests."""

import pandas as pd

from detection.history import CELL

MONTHS = pd.period_range("2020-01", "2022-12", freq="M")
COUNTS = ["complaints", "crashes", "fires", "injured", "deaths"]


def tables(complaints, recalls=(), months=MONTHS):
    """Each complaint row: model, part, month number, how many."""
    monthly = pd.DataFrame(
        [
            ("MAKE", m, 2018, p, months[at].to_timestamp(), n, 0, 0, 0, 0)
            for m, p, at, n in complaints
        ],
        columns=[*CELL, "month", *COUNTS],
    )
    first = pd.DataFrame(
        [("MAKE", m, 2018, p, months[at].to_timestamp()) for m, p, at in recalls],
        columns=[*CELL, "first_recall_date"],
    )
    return monthly, first


def steady(model, part, count=1, months=MONTHS):
    return [(model, part, at, count) for at in range(len(months))]
