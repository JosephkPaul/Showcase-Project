"""The lists as they were published. Later recalls show how good the model really is.

A replay of the past can contain a mistake that nobody notices. A list that is older than the
recall cannot know it.
"""

import pandas as pd

from detection.history import CELL
from detection.model import HORIZON

COLUMNS = [*CELL, "model_years", "month", "place", "score"]


def came_true(published: pd.DataFrame, recalls: pd.DataFrame) -> pd.DataFrame:
    """The listed parts that were recalled within 12 months after the month of their list, each
    with the recall that came first. Expects the columns of gold.first_recalls."""
    # A warning covers several model years, and the recall of one is enough.
    years = published.drop(columns="model_year").explode("model_years")
    years = years.rename(columns={"model_years": "model_year"}).astype({"model_year": int})
    found = years.merge(recalls, on=CELL)
    listed, recalled = pd.to_datetime(found.month), pd.to_datetime(found.first_recall_date)
    after, until = (listed + pd.DateOffset(months=months) for months in (1, HORIZON + 1))
    found = found[(recalled >= after) & (recalled < until)]
    return found.sort_values("first_recall_date").drop_duplicates(["month", "place"])


def scorecard(published: pd.DataFrame, recalls: pd.DataFrame) -> pd.DataFrame:
    """For each list: how many of its warnings came true. Until `finished_on`, it can still grow."""
    lists = published.groupby("month", as_index=False).agg(warnings=("place", "size"))
    true = came_true(published, recalls).groupby("month").size()
    finished = pd.to_datetime(lists.month) + pd.DateOffset(months=HORIZON + 1)
    return lists.assign(
        followed_by_recall=lists.month.map(true).fillna(0).astype(int),
        finished_on=finished.dt.date,
    )
