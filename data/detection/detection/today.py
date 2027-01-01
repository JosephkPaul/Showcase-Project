"""The finished model: learns from every month with a known answer, then ranks today's parts."""

import numpy as np
import pandas as pd

from detection.compare import FIRST_MONTH, model_years
from detection.history import CELL
from detection.model import HORIZON, examples, features, reasons, risk_model
from detection.replay import candidates, pick
from detection.scores import fit_priors


def final_model(history):
    """Months of the last year are left out, because their answers are not complete yet."""
    last = len(history.months) - 1
    priors = fit_priors(history, last - 1)
    rows, answers = examples(history, range(FIRST_MONTH, last - HORIZON + 1), priors)
    return risk_model().fit(rows, answers), priors, rows, answers


def weights(model) -> pd.Series:
    names = [name.split("__")[-1] for name in model[0].get_feature_names_out()]
    return pd.Series(model[-1].coef_[0], names).sort_values(key=np.abs, ascending=False)


def warnings(history, model, priors, most=200):
    """The list after the last full month, because this month is not finished."""
    month = len(history.months) - 2
    rows = features(history, month, priors)
    score = model.predict_proba(rows)[:, 1]
    picked = pick(history, np.flatnonzero(candidates(history, month)), score, most)
    best = [cell for cell, _ in picked]
    numbers = rows.loc[best, ["last_3_months", "last_12_months", "crashes", "fires", "injured"]]
    return pd.concat([history.cells.loc[best, CELL], numbers.astype(int)], axis=1).assign(
        # The numbers and the score are those of the most suspicious model year.
        model_year=history.cells.model_year.loc[best].astype(int),
        model_years=[model_years(history, covers) for _, covers in picked],
        # High scores promise too much (see `promises`), so people get a place, not a percentage.
        place=range(1, len(best) + 1),
        score=score[best],
        reasons=reasons(model, rows.loc[best]),
        month=history.months[month].to_timestamp().date(),
    )
