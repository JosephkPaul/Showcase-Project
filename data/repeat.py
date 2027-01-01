"""Repeats the replay without Databricks: from the public files to the table in the guide.

Everybody can check our numbers with it. It needs Java, 2 GB of disk space and about six minutes:

cd data
uv run --project detection --with pyspark --with pyarrow --with httpx --with fsspec \
  python repeat.py --years 2015 2016 2017 2018

--reach 0 1 3 compares how many model years one warning covers (decision 27),
--ages 0 1 3 5 shows what happens if nobody trains the model again (decision 8),
--errors shows where the model is wrong, and with --make NISSAN every warning of this make, and
--false-complaints 2022 shows how many of them put a healthy car on the list (decision 28).

The only difference: Databricks also knows the parts that our text model suggested. They change
the results by less than luck does.
"""

import argparse
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pandas as pd
from fsspec.implementations.local import LocalFileSystem
from pyspark.sql import DataFrame, SparkSession, Window
from pyspark.sql import functions as F

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE / "fetcher"), str(HERE / "pipeline/src")]

from fetcher.archive import Archive  # noqa: E402
from fetcher.jobs import fetch, publish  # noqa: E402
from fetcher.sources import BASE_URL, Source, sources  # noqa: E402
from recall_radar import cleaning, summaries  # noqa: E402

from detection.compare import (  # noqa: E402
    FIRST_MONTH,
    compare,
    grown_old,
    interval,
    months_of,
    outcomes,
    summarize,
    with_names,
)
from detection.errors import overlooked, results_by, results_by_year  # noqa: E402
from detection.flood import fooled  # noqa: E402
from detection.history import History, build_history  # noqa: E402
from detection.model import HORIZON, examples, features, risk_model  # noqa: E402
from detection.replay import REACH, replay  # noqa: E402
from detection.scores import fit_priors  # noqa: E402

# For the years before 2020, the replay needs more of the past than the product does.
OLDER = [
    Source(
        "complaints_2010_2014",
        "complaints",
        (f"{BASE_URL}/cmpl/COMPLAINTS_RECEIVED_2010-2014.zip",),
        51,
    ),
    Source("recalls_pre_2010", "recalls", (f"{BASE_URL}/rcl/FLAT_RCL_PRE_2010.zip",), 27),
]


def download(folder: Path) -> Path:
    now = datetime.now(UTC)
    archive, landing = Archive(LocalFileSystem(), str(folder / "archive")), folder / "landing"
    with httpx.Client(timeout=60, follow_redirects=True) as http:
        for source in [*OLDER, *sources(now.date())]:
            if source.dataset in ("complaints", "recalls"):
                fetch(source, archive, http, now)
                publish(source, archive, landing)
                print(source.name, archive.latest(source.name)["rows"], "rows", flush=True)
    return landing


def newest(rows: DataFrame) -> DataFrame:
    """Each record once. In Databricks, AUTO CDC does this."""
    order = Window.partitionBy("record_key").orderBy(F.col("source_row_id").desc())
    return rows.withColumn("place", F.row_number().over(order)).where("place = 1")


def tables(landing: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    spark = (
        SparkSession.builder.master("local[*]")
        .config("spark.driver.memory", "8g")
        .config("spark.sql.shuffle.partitions", 16)
        .config("spark.sql.session.timeZone", "UTC")
        .getOrCreate()
    )

    def lines(dataset: str) -> DataFrame:
        files = spark.read.option("recursiveFileLookup", "true").text(str(landing / dataset))
        return files.withColumn("snapshot", F.lit("today"))

    complaints = cleaning.check_complaints(lines("complaints"))
    recalls = cleaning.check_recalls(lines("recalls"))
    for name, checked in {"complaints": complaints, "recalls": recalls}.items():
        print(name, "refused:", checked.where("problem IS NOT NULL").count(), flush=True)
    complaints, recalls = cleaning.clean_complaints(complaints), cleaning.clean_recalls(recalls)
    monthly = summaries.monthly_complaints(newest(complaints)).toPandas()
    first = summaries.first_recalls(newest(recalls)).toPandas()
    spark.stop()
    return monthly, first


def show(history: History, years: list[int], per_month: int, reach: int) -> pd.DataFrame:
    alerts = compare(history, years, per_month, reach)
    results = summarize(alerts, history)
    print(f"\n{years}, a warning covers {reach} model years before and after its own")
    print(results.round(3).to_string(index=False))
    measures = ["precision", "caught", "median_lead_months", "repeated"]
    means = results.groupby("way", sort=False)[measures].mean().sort_values("precision")
    print(means.round(3).to_string())
    for measure, rows in outcomes(alerts, history).items():
        for other in means.index.drop("model"):
            low, high = interval(rows, history, "model", other)
            print(f"{measure}, model minus {other}: {low:+.3f} to {high:+.3f}", flush=True)
    return alerts


def show_errors(history: History, alerts: pd.DataFrame, make: str | None):
    """Where is the model wrong, and why does it overlook a recall?"""
    for column in ("make", "component_group"):
        print(results_by(column, alerts, history).head(24).round(3).to_string())
    print(results_by_year(alerts, history).round(2).to_string())
    missed = overlooked(alerts, history)
    print(missed.why.value_counts(normalize=True).round(3).to_string())
    print(pd.crosstab(missed.make, missed.why, margins=True).nlargest(20, "All").to_string())
    if make:
        named = with_names(alerts[alerts.way == "model"], history).drop(columns=["way", "score"])
        print(named[named.make == make].sort_values("month").to_string(index=False))
        print(missed[missed.make == make].to_string(index=False), flush=True)


def show_gain(history: History, alerts: dict[int, pd.DataFrame]):
    """What does our model gain when one warning covers more model years?"""
    ours = [some[some.way == "model"].assign(way=f"reach {at}") for at, some in alerts.items()]
    first, *others = ours
    for other in others:
        ways = other.way.iloc[0], first.way.iloc[0]
        for measure, rows in outcomes(pd.concat([first, other]), history).items():
            low, high = interval(rows, history, *ways)
            print(f"{measure}, {' minus '.join(ways)}: {low:+.3f} to {high:+.3f}", flush=True)


def show_ages(history: History, years: list[int], ages: list[int], per_month: int):
    alerts = grown_old(history, years, ages, per_month)
    print(f"\n{years}, with a model that nobody trains again")
    measures = ["precision", "caught"]
    results = summarize(alerts, history).pivot(index="year", columns="way", values=measures)
    print(results.round(3).to_string())
    young, *others = alerts.way.unique()
    for measure, rows in outcomes(alerts, history).items():
        print(rows.groupby("way", sort=False).success.mean().round(3).to_string())
        for old in others:
            low, high = interval(rows, history, old, young)
            print(f"{measure}, {old} minus {young}: {low:+.3f} to {high:+.3f}", flush=True)


def show_trials(history: History, years: list[int], per_month: int):
    """Our model warns about air bags too often. Does one of these ideas help?"""
    alerts = []
    for year in years:
        months = months_of(history, year)
        end = months.start - HORIZON
        priors = fit_priors(history, months.start - 1)

        def learned(model, first):
            model.fit(*examples(history, range(first, end), priors))  # noqa: B023
            return lambda h, m: model.predict_proba(features(h, m, priors))[:, 1]  # noqa: B023

        without_parts = risk_model()
        without_parts.steps[0][1].transformers.pop()
        ours = learned(risk_model(), FIRST_MONTH)
        trials = {
            "model": (ours, {}),
            "no weight for each part": (learned(without_parts, FIRST_MONTH), {}),
            "learns from 5 years": (learned(risk_model(), max(FIRST_MONTH, end - 60)), {}),
            "learns from 3 years": (learned(risk_model(), max(FIRST_MONTH, end - 36)), {}),
            "at most 5 of one part": (ours, {"of_one_part": 5}),
            "at most 3 of one part": (ours, {"of_one_part": 3}),
        }
        for way, (score, limits) in trials.items():
            found = replay(history, score, months, per_month, **limits)
            alerts.append(found.assign(way=way, year=year))
    alerts = pd.concat(alerts, ignore_index=True)
    print(f"\n{years}, trials")
    alerts["part"] = history.cells.component_group.to_numpy()[alerts.cell]
    bags = alerts[alerts.part == "AIR BAGS"]
    print(
        bags.groupby("way").months_to_recall.agg(["size", lambda s: (s <= 12).mean()]).to_string()
    )
    for measure, rows in outcomes(alerts, history).items():
        print(rows.groupby("way", sort=False).success.mean().round(3).to_string())
        for way in alerts.way.unique()[1:]:
            low, high = interval(rows, history, way, "model")
            print(f"{measure}, {way} minus model: {low:+.3f} to {high:+.3f}", flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--years", type=int, nargs="+", action="append", default=[])
    parser.add_argument("--per-month", type=int, default=20)
    parser.add_argument("--reach", type=int, nargs="+", default=[REACH])
    parser.add_argument("--ages", type=int, nargs="+", help="in years, such as 0 1 3 5")
    parser.add_argument("--errors", action="store_true")
    parser.add_argument("--trials", action="store_true")
    parser.add_argument("--make", help="shows the errors of this make, such as NISSAN")
    parser.add_argument("--false-complaints", type=int, help="a year, such as 2022")
    options = parser.parse_args()
    with tempfile.TemporaryDirectory() as folder:
        monthly, first = tables(download(Path(folder)))
    history = build_history(monthly, first)
    print(len(history.cells), "vehicle parts,", history.months[0], "to", history.months[-1])
    for years in options.years:
        reaches = {at: show(history, years, options.per_month, at) for at in options.reach}
        show_gain(history, reaches)
        if options.errors:
            show_errors(history, reaches[options.reach[-1]], options.make)
        if options.trials:
            show_trials(history, years, options.per_month)
        if options.ages:
            show_ages(history, years, options.ages, options.per_month)
    if options.false_complaints:
        print(fooled(history, options.false_complaints, options.per_month).round(2).to_string())


if __name__ == "__main__":
    main()
