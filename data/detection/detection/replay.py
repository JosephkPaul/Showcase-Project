"""Goes back in time: each month, flag the most suspicious parts using only what was known then."""

from collections.abc import Callable

import numpy as np
import pandas as pd

from detection.history import MODEL_PART, History

Score = Callable[[History, int], np.ndarray]
# One warning covers this many model years before and after its own.
REACH = 3


def candidates(history: History, month: int, minimum: int = 3) -> np.ndarray:
    """Cells worth ranking: a few recent complaints, and no recall for this part so far."""
    return (history.window("complaints", month, 12) >= minimum) & (history.recall > month)


def pick(
    history: History,
    cells: np.ndarray,
    values: np.ndarray,
    most: int,
    reach: int = REACH,
    of_one_part: int | None = None,
) -> list[tuple[int, np.ndarray]]:
    """The best cells, and for each one the cells that belong to the same warning.

    These are the same part of the same model, a few model years older or newer. The agency's own
    investigations cover several model years too, and nobody wants to read about one car twice.
    """
    model_part, year = history.group(*MODEL_PART), history.cells.model_year.to_numpy()
    part = history.group("component_group")
    free = np.zeros(len(history.cells), dtype=bool)
    free[cells] = True
    picked = []
    for cell in cells[np.argsort(-values[cells], kind="stable")]:
        if len(picked) == most:
            break
        if free[cell]:
            near = (model_part == model_part[cell]) & (np.abs(year - year[cell]) <= reach)
            picked.append((int(cell), np.flatnonzero(free & near)))
            free &= ~near
            if sum(part[other] == part[cell] for other, _ in picked) == of_one_part:
                free &= part != part[cell]
    return picked


def replay(
    history: History,
    score: Score,
    months: range,
    per_month: int = 20,
    reach: int = REACH,
    of_one_part: int | None = None,
) -> pd.DataFrame:
    """Flags the best new parts every month. A part that belongs to an old warning is not new."""
    model_part, year = history.group(*MODEL_PART), history.cells.model_year.to_numpy()
    flagged = np.zeros(len(history.cells), dtype=bool)
    alerts = []
    for month in months:
        cells = np.flatnonzero(candidates(history, month) & ~flagged)
        values = score(history, month)
        for cell, covers in pick(history, cells, values, per_month, reach, of_one_part):
            soonest = history.recall[covers].min() - month
            alerts.append((cell, month, float(values[cell]), covers, soonest))
            flagged |= (model_part == model_part[cell]) & (np.abs(year - year[cell]) <= reach)
    return pd.DataFrame(alerts, columns=["cell", "month", "score", "covers", "months_to_recall"])


def noticeable_recalls(alerts: pd.DataFrame, history: History, months: range) -> pd.DataFrame:
    """The recalls with at least five complaints before them, and whether an alert came first."""
    totals = history.counts["complaints"].cumsum(axis=1)
    recalled = np.flatnonzero((history.recall > months.start) & (history.recall <= months.stop))
    month = history.recall[recalled].astype(int)
    cells = pd.DataFrame(
        {
            "cell": recalled,
            "part": history.group(*MODEL_PART)[recalled],
            "month": month,
            "before": totals[recalled, month - 1],
            "caught": np.isin(recalled, np.concatenate([*alerts.covers, []])),
        }
    )
    # Several model years of one model in one month are one recall.
    recalls = cells.groupby(["part", "month"], as_index=False).agg(
        {"cell": "first", "before": "sum", "caught": "any"}
    )
    return recalls[recalls.before >= 5]


def evaluate(alerts: pd.DataFrame, history: History, months: range, horizon: int = 12) -> dict:
    """Precision: how many alerts were right. Caught: how many noticeable recalls had an alert.
    Repeated: how many alerts were about a model and part that already had one."""
    right = alerts.months_to_recall <= horizon
    recalls = noticeable_recalls(alerts, history, months)
    model_part = pd.Series(history.group(*MODEL_PART)[alerts.cell])
    return {
        "alerts": len(alerts),
        "precision": float(right.mean()),
        "noticeable_recalls": len(recalls),
        "caught": float(recalls.caught.sum() / max(len(recalls), 1)),
        "median_lead_months": float(alerts.months_to_recall[right].median()),
        "repeated": float(model_part.duplicated().mean()),
    }
