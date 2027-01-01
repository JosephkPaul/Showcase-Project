"""Reads the recall file without Spark, for the count on the website (data/scorecard.py).

It follows the rules of cleaning.py and summaries.py, and a test checks that both find the same.
"""

from collections.abc import Iterable
from datetime import date, datetime

from recall_radar.layouts import RECALLS, SHARED_COMPONENT


def first_recalls(lines: Iterable[str]) -> list[dict]:
    """The same as gold.first_recalls, with the number of the campaign that came first."""
    first: dict[tuple, tuple[date, str]] = {}
    for line in lines:
        values = [value.strip() for value in line.split("\t")]
        if len(values) < len(RECALLS):
            continue
        row = dict(zip(RECALLS, values, strict=False))
        try:
            reported = datetime.strptime(row["RCDATE"], "%Y%m%d").date()
        except ValueError:
            continue
        if row["RCLTYPECD"] != "V" or not row["CAMPNO"] or not row["COMPNAME"]:
            continue
        group = row["COMPNAME"].upper().split(":")[0].strip()
        year = int(row["YEARTXT"]) if row["YEARTXT"].isdigit() else 9999
        part = (
            row["MAKETXT"].upper(),
            row["MODELTXT"].upper(),
            None if year == 9999 else year,
            SHARED_COMPONENT.get(group, group),
        )
        found = (reported, row["CAMPNO"])
        first[part] = min(first.get(part, found), found)
    names = ["make", "model", "model_year", "component_group"]
    return [
        dict(zip(names, part, strict=True)) | {"first_recall_date": reported, "campaign": campaign}
        for part, (reported, campaign) in first.items()
    ]
