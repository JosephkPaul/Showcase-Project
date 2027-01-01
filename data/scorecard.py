"""Counts how many warnings of our published lists came true. The website shows the answer.

Everybody can run it, without an account:

cd data
uv run --project detection --with httpx python scorecard.py

A list in the folder `published` never changes. Git shows on which day it was written.
"""

import json
import sys
import tempfile
from datetime import date
from pathlib import Path

import httpx
import pandas as pd

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE / "fetcher"), str(HERE / "pipeline/src")]

from fetcher.files import read_lines  # noqa: E402
from fetcher.sources import sources  # noqa: E402
from recall_radar.without_spark import first_recalls  # noqa: E402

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


def newest_recalls() -> pd.DataFrame:
    [source] = [one for one in sources(date.today()) if one.dataset == "recalls"]
    answer = httpx.get(source.urls[0], timeout=120, follow_redirects=True).raise_for_status()
    with tempfile.TemporaryDirectory() as folder:
        file = Path(folder) / "recalls.zip"
        file.write_bytes(answer.content)
        return pd.DataFrame(first_recalls(read_lines(file)))


def main():
    published, recalls = published_lists(), newest_recalls()
    newest = recalls.first_recall_date.max()
    print(len(recalls), "recalled parts, the newest from", newest)

    # If the agency writes its names in another way one day, nothing would ever come true.
    vehicles = ["make", "model", "model_year"]
    known = published.merge(recalls[vehicles].drop_duplicates())
    print(len(known), "of", len(published), "warnings are about a vehicle that had some recall")
    if known.empty:
        sys.exit("No vehicle of our lists is in the file. Did its names change?")

    found = came_true(published, recalls).rename(columns={"component_group": "part"})
    found["reported"] = found.first_recall_date.astype(str)
    shown = ["place", "make", "model", "model_year", "part", "campaign", "reported"]
    lists = [
        {
            "month": card.month,
            "published_on": published[published.month == card.month].published_on.iloc[0],
            "finished_on": str(card.finished_on),
            "warnings": int(card.warnings),
            "recalled": found[found.month == card.month][shown].to_dict("records"),
        }
        for card in scorecard(published, recalls).itertuples(index=False)
    ]
    text = json.dumps({"newest_recall": str(newest), "lists": lists}, indent=1)
    print(text)
    WEBSITE.write_text(text + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
