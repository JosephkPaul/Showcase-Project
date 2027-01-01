"""Counts how many warnings of our published lists came true. The website shows the answer.

Everybody can run it, without an account:

cd data
uv run --project detection --with httpx python scorecard.py

A list in the folder `published` never changes. Git shows on which day it was written.
"""

import csv
import io
import json
import sys
from datetime import date
from pathlib import Path

import httpx
import pandas as pd

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE / "fetcher"), str(HERE / "pipeline/src")]

from fetcher.sources import sources  # noqa: E402
from recall_radar.layouts import RECALLS, SHARED_COMPONENT  # noqa: E402

from detection.history import CELL  # noqa: E402
from detection.published import came_true, scorecard  # noqa: E402

WEBSITE = HERE.parent / "services/web/demo/scorecard.json"


def published_lists() -> pd.DataFrame:
    """Every list that we ever published, in the form of gold.published_warnings."""
    lists = [json.loads(path.read_text()) for path in sorted((HERE / "published").glob("*.json"))]
    rows = [
        warning | {"month": one["month"], "published_on": one["published_on"]}
        for one in lists
        for warning in one["warnings"]
    ]
    return pd.DataFrame(rows).rename(columns={"part": "component_group"})


def first_recalls() -> pd.DataFrame:
    """The first recall of each part of each vehicle, from the newest file of the agency. It is the
    same as gold.first_recalls, but it also keeps the number and the text."""
    [source] = [one for one in sources(date.today()) if one.dataset == "recalls"]
    answer = httpx.get(source.urls[0], timeout=120, follow_redirects=True).raise_for_status()
    rows = pd.read_csv(
        io.BytesIO(answer.content),
        compression="zip",
        sep="\t",
        names=RECALLS,
        dtype=str,
        encoding="latin-1",
        quoting=csv.QUOTE_NONE,
        on_bad_lines="warn",
    )
    rows = rows[rows.RCLTYPECD == "V"]
    group = rows.COMPNAME.str.upper().str.split(":").str[0].str.strip()
    return (
        pd.DataFrame(
            {
                "make": rows.MAKETXT.str.upper(),
                "model": rows.MODELTXT.str.upper(),
                "model_year": pd.to_numeric(rows.YEARTXT),
                "component_group": group.replace(SHARED_COMPONENT),
                "first_recall_date": pd.to_datetime(rows.RCDATE, format="%Y%m%d"),
                "campaign": rows.CAMPNO,
                "defect": rows.DESC_DEFECT,
            }
        )
        .sort_values(["first_recall_date", "campaign"])
        .drop_duplicates(CELL)
    )


def main():
    published, recalls = published_lists(), first_recalls()
    newest = recalls.first_recall_date.max().date()
    print(len(recalls), "recalled parts, the newest from", newest)
    found = came_true(published, recalls)
    found["reported"] = found.first_recall_date.dt.date.astype(str)
    found = found.rename(columns={"component_group": "part"})
    shown = ["place", "make", "model", "model_year", "part", "campaign", "reported", "defect"]
    cards = [
        {
            "month": card.month,
            "published_on": published[published.month == card.month].published_on.iloc[0],
            "finished_on": str(card.finished_on),
            "warnings": int(card.warnings),
            "recalled": found[found.month == card.month][shown].to_dict("records"),
        }
        for card in scorecard(published, recalls).itertuples(index=False)
    ]
    result = {"checked_on": str(date.today()), "newest_recall": str(newest), "lists": cards}
    text = json.dumps(result, indent=1, ensure_ascii=False)
    print(text)
    WEBSITE.write_text(text + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
