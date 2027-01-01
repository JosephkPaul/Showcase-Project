"""Compares ways to rank the cells. Every way gets the same months and the same number of alerts."""

import numpy as np
import pandas as pd

from detection.history import CELL, History
from detection.model import HORIZON, examples, features, risk_model, trees
from detection.replay import REACH, Score, evaluate, noticeable_recalls, replay
from detection.scores import cautious_ratio, expected, fit_priors, surge

FIRST_MONTH = 14


def ways_to_rank(history: History, start: int) -> dict[str, Score]:
    """Whatever a way learns, it learns from answers that were complete before `start`."""
    priors = fit_priors(history, start - 1)
    rows, answers = examples(history, range(FIRST_MONTH, start - HORIZON), priors)

    def learned(model):
        model.fit(rows, answers)
        return lambda h, m: model.predict_proba(features(h, m, priors))[:, 1]

    rng = np.random.default_rng(0)
    return {
        "chance": lambda h, m: rng.random(len(h.cells)),
        "count": lambda h, m: h.window("complaints", m, 12),
        "growth": lambda h, m: h.window("complaints", m, 3) * 4 - h.window("complaints", m, 12),
        "ratio": lambda h, m: cautious_ratio(
            h.window("complaints", m, 12), expected(h, m), priors.mix
        ),
        "surge": lambda h, m: surge(h, m, priors.past),
        "trees": learned(trees()),
        "model": learned(risk_model()),
    }


def compare(history: History, years: list[int], per_month: int, reach: int = REACH) -> pd.DataFrame:
    """Every alert of every way. Each year is judged by what was learned before it."""
    alerts = []
    for year in years:
        months = months_of(history, year)
        for way, score in ways_to_rank(history, months.start).items():
            found = replay(history, score, months, per_month, reach)
            alerts.append(found.assign(way=way, year=year))
    return pd.concat(alerts, ignore_index=True)


def grown_old(history: History, years: list[int], ages: list[int], per_month: int) -> pd.DataFrame:
    """What if nobody trains our model again? The same years, with weights from years before."""

    def learned_before(start: int) -> Score:
        priors = fit_priors(history, start - 1)
        rows, answers = examples(history, range(FIRST_MONTH, start - HORIZON), priors)
        model = risk_model().fit(rows, answers)
        return lambda h, m: model.predict_proba(features(h, m, priors))[:, 1]

    alerts = []
    for year in years:
        months = months_of(history, year)
        for age in ages:
            score = learned_before(months.start - 12 * age)
            found = replay(history, score, months, per_month)
            alerts.append(found.assign(way=f"{age} years old", year=year))
    return pd.concat(alerts, ignore_index=True)


def months_of(history: History, year: int) -> range:
    """The months of a year whose answers are complete by now."""
    start = (pd.Period(f"{year}-01", "M") - history.months[0]).n
    return range(start, min(start + 12, len(history.months) - HORIZON))


def model_years(history: History, cells: np.ndarray) -> list[int]:
    return sorted(history.cells.model_year.to_numpy()[cells].astype(int).tolist())


def with_names(alerts: pd.DataFrame, history: History) -> pd.DataFrame:
    """The alerts as people read them: which vehicle, which part, which month."""
    cells = history.cells.loc[alerts.cell, CELL].reset_index(drop=True)
    return cells.assign(
        model_year=cells.model_year.astype(int),
        model_years=[model_years(history, covers) for covers in alerts.covers],
        way=alerts.way.to_numpy(),
        month=[history.months[month].to_timestamp().date() for month in alerts.month],
        score=alerts.score.to_numpy(),
        # Empty when no recall has followed so far.
        months_to_recall=alerts.months_to_recall.replace(np.inf, np.nan).to_numpy(),
    )


def summarize(alerts: pd.DataFrame, history: History) -> pd.DataFrame:
    results = [
        {"way": way, "year": year, **evaluate(some, history, months_of(history, year), HORIZON)}
        for (way, year), some in alerts.groupby(["way", "year"], sort=False)
    ]
    return pd.DataFrame(results)


def promises(alerts: pd.DataFrame) -> pd.DataFrame:
    """Do the chances of the model hold? Compares what it said with what happened."""
    model = alerts[alerts.way == "model"]
    said = pd.cut(model.score, [0, 0.1, 0.2, 0.3, 0.5, 1])
    groups = model.assign(right=model.months_to_recall <= HORIZON).groupby(said, observed=True)
    return groups.agg(warnings=("cell", "size"), said=("score", "mean"), happened=("right", "mean"))


def outcomes(alerts: pd.DataFrame, history: History) -> dict[str, pd.DataFrame]:
    """Every single success and failure: for each alert, and for each recall one could notice."""
    recalls = [
        noticeable_recalls(some, history, months_of(history, year)).assign(way=way)
        for (way, year), some in alerts.groupby(["way", "year"], sort=False)
    ]
    return {
        "right": alerts.assign(success=alerts.months_to_recall <= HORIZON),
        "caught": pd.concat(recalls).rename(columns={"caught": "success"}),
    }


def by_make(alerts: pd.DataFrame, history: History) -> pd.DataFrame:
    """Does our model accuse some makes too often, or overlook others?"""
    found = outcomes(alerts[alerts.way == "model"], history)
    shares = {
        measure: rows.groupby(history.cells.make.to_numpy()[rows.cell]).success.agg(
            ["size", "mean"]
        )
        for measure, rows in found.items()
    }
    return pd.concat(shares, axis=1).sort_values(("right", "size"), ascending=False)


def interval(rows: pd.DataFrame, history: History, way: str, other: str, rounds: int = 2000):
    """How sure is it that one way is better? The 95% range of the difference in successes.

    Parts of one vehicle are often recalled together, so they are drawn together.
    """
    use = rows[rows.way.isin([way, other])]
    vehicle = history.group("make", "model")[use.cell]
    success = use.success.to_numpy(dtype=float)
    first = (use.way == way).to_numpy()
    rng = np.random.default_rng(0)
    differences = []
    for _ in range(rounds):
        times = rng.poisson(1, vehicle.max() + 1)[vehicle]
        a = np.average(success[first], weights=times[first])
        b = np.average(success[~first], weights=times[~first])
        differences.append(a - b)
    low, high = np.quantile(differences, [0.025, 0.975])
    return float(low), float(high)
