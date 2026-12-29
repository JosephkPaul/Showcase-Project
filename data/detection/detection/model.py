"""A model that learns from past recalls which complaint patterns came before them."""

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier

from detection.history import History
from detection.replay import candidates
from detection.scores import cautious_ratio, expected

HORIZON = 12


def features(history: History, month: int, prior: tuple[float, float]) -> pd.DataFrame:
    """Everything here was public by the end of the month."""
    year = history.window("complaints", month, 12)
    expectation = expected(history, month)
    cells = history.cells
    model_part = cells.groupby(["make", "model", "component_group"], sort=False).ngroup()
    recalled = history.recall <= month
    siblings = np.bincount(model_part, recalled)[model_part] - recalled
    return pd.DataFrame(
        {
            "last_3_months": history.window("complaints", month, 3),
            "last_12_months": year,
            "last_24_months": history.window("complaints", month, 24),
            "expected": expectation,
            "cautious_ratio": cautious_ratio(year, expectation, prior),
            "growth": (history.window("complaints", month, 6) * 2 + 1) / (year + 1),
            "crashes": history.window("crashes", month, 12),
            "fires": history.window("fires", month, 12),
            "injured": history.window("injured", month, 12),
            "deaths": history.window("deaths", month, 12),
            "age": history.months[month].year - cells.model_year.to_numpy(dtype=float),
            "other_years": np.bincount(model_part, year)[model_part] - year,
            "other_years_recalled": siblings,
            "part": cells.component_group.astype("category").cat.codes,
        }
    )


def train(history: History, months: range, prior: tuple[float, float]):
    """Each example is a cell in a past month. The answer is whether a recall followed in a year."""
    rows, answers = [], []
    for month in months:
        use = candidates(history, month)
        rows.append(features(history, month, prior)[use])
        answers.append(history.recall[use] <= month + HORIZON)
    model = HistGradientBoostingClassifier(
        learning_rate=0.05,
        max_iter=200,
        max_leaf_nodes=15,
        min_samples_leaf=50,
        l2_regularization=1.0,
        categorical_features=["part"],
        random_state=0,
    )
    return model.fit(pd.concat(rows), np.concatenate(answers))
