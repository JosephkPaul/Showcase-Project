"""Where is our model wrong, and why? Averages hide this."""

from functools import cache

import numpy as np
import pandas as pd

from detection.compare import interval, outcomes
from detection.history import CELL, MODEL_PART, History
from detection.model import HORIZON
from detection.replay import REACH, candidates


def results_by(column: str, alerts: pd.DataFrame, history: History) -> pd.DataFrame:
    """Is our model equally good for every make, or for every part?

    Groups with 30 warnings or more are also compared with all others: how much more or less often
    were they right (95% range)?
    """
    names = history.cells[column].to_numpy()
    found = outcomes(alerts[alerts.way == "model"], history)
    tables = {
        measure: rows.groupby(names[rows.cell]).success.agg(["size", "mean"])
        for measure, rows in found.items()
    }
    warnings, ranges = found["right"], {}
    for name, size in tables["right"]["size"].items():
        if size >= 30:
            sides = np.where(names[warnings.cell] == name, "this", "others")
            ranges[name] = interval(warnings.assign(way=sides), history, "this", "others")
    tables["right, against the others"] = pd.DataFrame(ranges, index=["low", "high"]).T
    return pd.concat(tables, axis=1).sort_values(("right", "size"), ascending=False)


def results_by_year(alerts: pd.DataFrame, history: History, most: int = 4) -> pd.DataFrame:
    """The parts with the most warnings: how many there were each year, and how many were right."""
    model = alerts[alerts.way == "model"]
    part = history.cells.component_group.to_numpy()[model.cell]
    found = model.assign(part=part, right=model.months_to_recall <= HORIZON)
    large = found.part.value_counts().index[:most]
    found["part"] = found.part.where(found.part.isin(large), "others")
    return found.pivot_table(index="year", columns="part", values="right", aggfunc=["size", "mean"])


def overlooked(alerts: pd.DataFrame, history: History) -> pd.DataFrame:
    """Every recall that drivers could have noticed and our model did not, and what was in the way.

    The replay begins anew every January, so some of them had their warning in the year before.
    """
    model = alerts[alerts.way == "model"]
    recalls = outcomes(model, history)["caught"]
    part, car = history.group(*MODEL_PART), history.group("make", "model")
    year, name = history.cells.model_year.to_numpy(), history.cells.component_group.to_numpy()
    usable = cache(lambda month: candidates(history, month))
    rows = []
    for recall in recalls[~recalls.success].itertuples():
        before = range(recall.month - HORIZON, recall.month)
        # One recall can cover several model years.
        cells = np.flatnonzero((part == part[recall.cell]) & (history.recall == recall.month))
        oldest, newest = year[cells].min() - REACH, year[cells].max() + REACH
        near = (car[model.cell] == car[recall.cell]) & model.month.isin(before)
        near &= (year[model.cell] >= oldest) & (year[model.cell] <= newest)
        warned = sorted(set(name[model.cell[near]]))
        if name[recall.cell] in warned:
            why = "warned in the year before"
        elif warned:
            why = "warned about another part"
        elif not any(usable(month)[cells].any() for month in before):
            why = "hardly any complaints lately"
        else:
            why = "other cars looked worse"
        when = history.months[recall.month]
        rows.append((*history.cells.loc[recall.cell, CELL], when, recall.before, why, warned))
    return pd.DataFrame(rows, columns=[*CELL, "recalled", "complaints", "why", "warned"])
