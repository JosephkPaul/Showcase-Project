"""Goes back in time: each month, flag the most suspicious cells using only what was known then."""

from collections.abc import Callable

import numpy as np
import pandas as pd

from detection.history import History

Score = Callable[[History, int], np.ndarray]


def candidates(history: History, month: int, minimum: int = 3) -> np.ndarray:
    """Cells worth ranking: a few recent complaints, and no recall for this part so far."""
    return (history.window("complaints", month, 12) >= minimum) & (history.recall > month)


def replay(history: History, score: Score, months: range, per_month: int = 20) -> pd.DataFrame:
    """Flags the best new cells every month. Each cell is flagged once at most."""
    flagged = np.zeros(len(history.cells), dtype=bool)
    alerts = []
    for month in months:
        open_cells = np.flatnonzero(candidates(history, month) & ~flagged)
        values = score(history, month)
        best = open_cells[np.argsort(-values[open_cells], kind="stable")[:per_month]]
        flagged[best] = True
        alerts += [(int(cell), month, float(values[cell])) for cell in best]
    result = pd.DataFrame(alerts, columns=["cell", "month", "score"])
    result["months_to_recall"] = history.recall[result.cell] - result.month
    return result


def evaluate(alerts: pd.DataFrame, history: History, months: range, horizon: int = 12) -> dict:
    """Precision: how many alerts were right. Caught: how many noticeable recalls had an alert."""
    right = alerts.months_to_recall <= horizon
    totals = history.counts["complaints"].cumsum(axis=1)
    recalled = np.flatnonzero((history.recall > months.start) & (history.recall <= months.stop))
    before = totals[recalled, history.recall[recalled].astype(int) - 1]
    noticeable = recalled[before >= 5]
    return {
        "alerts": len(alerts),
        "precision": float(right.mean()),
        "noticeable_recalls": len(noticeable),
        "caught": float(np.isin(noticeable, alerts.cell).sum() / max(len(noticeable), 1)),
        "median_lead_months": float(alerts.months_to_recall[right].median()),
    }
