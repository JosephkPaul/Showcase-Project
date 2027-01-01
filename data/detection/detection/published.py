"""The lists as they were published. Later recalls show how good the model really is.

A replay of the past can contain a mistake that nobody notices. A list that is older than the
recall cannot know it.
"""

import pandas as pd

from detection.history import CELL
from detection.model import HORIZON

COLUMNS = [*CELL, "model_years", "month", "place", "score"]


def scorecard(published: pd.DataFrame, recalls: pd.DataFrame) -> pd.DataFrame:
    """For each list: how many of its warnings were followed by a recall within 12 months.

    Until `finished_on`, the number can still grow. Expects gold.first_recalls.
    """
    years = published.drop(columns="model_year").explode("model_years")
    years = years.rename(columns={"model_years": "model_year"}).astype({"model_year": int})
    found = years.merge(recalls[[*CELL, "first_recall_date"]], on=CELL, how="left")
    listed, recalled = pd.to_datetime(found.month), pd.to_datetime(found.first_recall_date)
    after, until = (listed + pd.DateOffset(months=months) for months in (1, HORIZON + 1))
    found["true"] = (recalled >= after) & (recalled < until)
    # A warning covers several model years, and the recall of one is enough.
    places = found.groupby(["month", "place"], as_index=False)["true"].any()
    lists = places.groupby("month", as_index=False).agg(
        warnings=("place", "size"), followed_by_recall=("true", "sum")
    )
    finished = pd.to_datetime(lists.month) + pd.DateOffset(months=HORIZON + 1)
    return lists.assign(finished_on=finished.dt.date)
