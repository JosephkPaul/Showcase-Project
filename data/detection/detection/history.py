"""Complaint counts as a grid: one row per vehicle and part, one column per month."""

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

VEHICLE = ["make", "model", "model_year"]
CELL = [*VEHICLE, "component_group"]
MODEL_PART = ["make", "model", "component_group"]
MEASURES = ["complaints", "crashes", "fires", "injured", "deaths"]


@dataclass(frozen=True)
class History:
    cells: pd.DataFrame
    months: pd.PeriodIndex
    counts: dict[str, np.ndarray]
    # The month of the first recall as a column number. Cells without a recall get infinity.
    recall: np.ndarray
    _groups: dict[tuple, np.ndarray] = field(default_factory=dict)

    def group(self, *columns: str) -> np.ndarray:
        """A number for each cell. Cells with the same values in these columns share it."""
        if columns not in self._groups:
            self._groups[columns] = self.cells.groupby(list(columns), sort=True).ngroup().to_numpy()
        return self._groups[columns]

    def window(self, measure: str, month: int, length: int) -> np.ndarray:
        """The total over the last months, up to and including this month. Never later."""
        return self.counts[measure][:, max(0, month - length + 1) : month + 1].sum(axis=1)


def build_history(monthly: pd.DataFrame, recalls: pd.DataFrame) -> History:
    """Expects gold.monthly_complaints and gold.first_recalls."""
    known = monthly[
        monthly.model_year.notna() & (monthly.component_group != "UNKNOWN OR OTHER")
    ].copy()
    known["month"] = pd.PeriodIndex(pd.to_datetime(known.month), freq="M")
    months = pd.period_range(known.month.min(), known.month.max(), freq="M")

    grouped = known.groupby(CELL, sort=True)
    row = grouped.ngroup().to_numpy()
    column = (known.month.astype("int64") - months[0].ordinal).to_numpy()
    cells = grouped.size().reset_index()[CELL]
    counts = {}
    for measure in MEASURES:
        grid = np.zeros((len(cells), len(months)), dtype=np.int32)
        np.add.at(grid, (row, column), known[measure].to_numpy(dtype=np.int32))
        counts[measure] = grid

    dates = cells.merge(recalls[[*CELL, "first_recall_date"]], on=CELL, how="left")
    recalled = pd.PeriodIndex(pd.to_datetime(dates.first_recall_date), freq="M")
    ordinal = np.where(recalled.isna(), np.inf, recalled.astype("int64") - months[0].ordinal)
    return History(cells, months, counts, ordinal)
