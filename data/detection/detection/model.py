"""A model that learns from past recalls which complaint patterns came before them."""

import numpy as np
import pandas as pd
from sklearn.compose import make_column_transformer
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, StandardScaler

from detection.history import History
from detection.replay import candidates
from detection.scores import Priors, cautious_ratio, expected, surge

HORIZON = 12


def features(history: History, month: int, priors: Priors) -> pd.DataFrame:
    """Everything here was public by the end of the month."""
    year = history.window("complaints", month, 12)
    recent = history.window("complaints", month, 3)
    expectation = expected(history, month)
    model_part = history.group("make", "model", "component_group")
    recalled = history.recall <= month
    lately = recalled & (history.recall > month - 24)
    active = history.window("complaints", month, 24) > 0

    def recall_rate(*columns):
        """The share of cells like this one that were recalled in the last two years."""
        group = history.group(*columns)
        return np.bincount(group, lately)[group] / (np.bincount(group, active)[group] + 5)

    return pd.DataFrame(
        {
            "last_month": history.window("complaints", month, 1),
            "last_3_months": recent,
            "last_12_months": year,
            "last_24_months": history.window("complaints", month, 24),
            "expected": expectation,
            "cautious_ratio": cautious_ratio(year, expectation, priors.mix),
            "surge": surge(history, month, priors.past),
            "crashes": history.window("crashes", month, 12),
            "fires": history.window("fires", month, 12),
            "injured": history.window("injured", month, 12),
            "deaths": history.window("deaths", month, 12),
            "age": np.maximum(
                history.months[month].year - history.cells.model_year.to_numpy(dtype=float), 0
            ),
            "other_years": np.bincount(model_part, year)[model_part] - year,
            "other_years_recent": np.bincount(model_part, recent)[model_part] - recent,
            "other_years_recalled": np.bincount(model_part, recalled)[model_part],
            "vehicle_recalls": recall_rate("make", "model", "model_year"),
            "make_recalls": recall_rate("make"),
            "make_part_recalls": recall_rate("make", "component_group"),
            "part_recalls": recall_rate("component_group"),
            "part": history.group("component_group"),
        }
    )


RECALL_HISTORY = [
    "other_years_recalled",
    "vehicle_recalls",
    "make_recalls",
    "make_part_recalls",
    "part_recalls",
]


def examples(history: History, months: range, priors: Priors):
    """Each example is a cell in a past month. The answer is whether a recall followed in a year."""
    rows, answers = [], []
    for month in months:
        use = candidates(history, month)
        rows.append(features(history, month, priors)[use])
        answers.append(history.recall[use] <= month + HORIZON)
    return pd.concat(rows, ignore_index=True), np.concatenate(answers)


def trees(leaves=6, leaf_size=200, rounds=300, rate=0.03):
    return HistGradientBoostingClassifier(
        learning_rate=rate,
        max_iter=rounds,
        max_leaf_nodes=leaves,
        min_samples_leaf=leaf_size,
        l2_regularization=1.0,
        categorical_features=["part"],
        random_state=0,
    )


def line(columns):
    numbers = [name for name in columns if name != "part"]
    return make_pipeline(
        make_column_transformer(
            (make_pipeline(FunctionTransformer(np.log1p), StandardScaler()), numbers),
            (OneHotEncoder(handle_unknown="ignore"), ["part"]),
        ),
        LogisticRegression(C=0.1, max_iter=1000),
    )
