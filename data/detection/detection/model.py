"""Learns from past recalls which complaint patterns came before them."""

import numpy as np
import pandas as pd
from sklearn.compose import make_column_transformer
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, StandardScaler

from detection.history import History
from detection.replay import candidates
from detection.scores import Priors, cautious_ratio, expected, surge

HORIZON = 12

# What each number means, in the words used for the reasons.
NUMBERS = {
    "last_month": "complaints in the last month",
    "last_3_months": "complaints in the last 3 months",
    "last_12_months": "complaints in the last 12 months",
    "last_24_months": "complaints in the last 24 months",
    "expected": "how much this vehicle is complained about in general",
    "cautious_ratio": "more complaints on this part than on similar vehicles",
    "surge": "a jump compared with its own past year",
    "crashes": "reported crashes",
    "fires": "reported fires",
    "injured": "reported injuries",
    "deaths": "reported deaths",
    "age": "how new the vehicle is",
    "other_years": "complaints on the same part in other model years",
    "other_years_recent": "recent complaints on the same part in other model years",
    "other_years_recalled": "other model years recalled for the same part",
    "vehicle_recalls": "recent recalls of this vehicle for other parts",
    "make_recalls": "how often this make has recalled lately",
    "make_part_recalls": "how often this make has recalled this part lately",
    "part_recalls": "how often this part is recalled lately",
}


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

    age = history.months[month].year - history.cells.model_year.to_numpy(dtype=float)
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
            "age": np.maximum(age, 0),
            "other_years": np.bincount(model_part, year)[model_part] - year,
            "other_years_recent": np.bincount(model_part, recent)[model_part] - recent,
            "other_years_recalled": np.bincount(model_part, recalled)[model_part],
            "vehicle_recalls": recall_rate("make", "model", "model_year"),
            "make_recalls": recall_rate("make"),
            "make_part_recalls": recall_rate("make", "component_group"),
            "part_recalls": recall_rate("component_group"),
        }
    ).assign(part=history.cells.component_group)


def examples(history: History, months: range, priors: Priors) -> tuple[pd.DataFrame, np.ndarray]:
    """Each example is a cell in a past month. The answer is whether a recall followed in a year."""
    rows, answers = [], []
    for month in months:
        use = candidates(history, month)
        rows.append(features(history, month, priors)[use])
        answers.append(history.recall[use] <= month + HORIZON)
    return pd.concat(rows, ignore_index=True), np.concatenate(answers)


def risk_model(weigh_parts: bool = True) -> Pipeline:
    """One weight per number. It beat the trees in the replay, and each weight can be explained.

    Each part has a weight too. Without these, the model is simpler, and it did better on the years
    that we use to choose. The year 2026 will decide between the two (decision 36).
    """
    numbers = make_pipeline(
        FunctionTransformer(np.log1p, feature_names_out="one-to-one"), StandardScaler()
    )
    columns = [(numbers, list(NUMBERS))]
    if weigh_parts:
        columns.append((OneHotEncoder(handle_unknown="ignore", sparse_output=False), ["part"]))
    return make_pipeline(
        make_column_transformer(*columns), LogisticRegression(alpha=10, max_iter=1000)
    )


def trees() -> Pipeline:
    """The usual strong choice for tables. Kept to show how it compares."""
    return make_pipeline(
        make_column_transformer(("passthrough", list(NUMBERS))),
        HistGradientBoostingClassifier(
            learning_rate=0.03,
            max_iter=300,
            max_leaf_nodes=6,
            min_samples_leaf=200,
            l2_regularization=1.0,
            random_state=0,
        ),
    )


def reasons(model: Pipeline, rows: pd.DataFrame, most: int = 3) -> list[list[str]]:
    """The numbers that raised each chance the most, compared with an average cell."""
    prepared = model[0].transform(rows)[:, : len(NUMBERS)]
    pushes = prepared * model[-1].coef_[0][: len(NUMBERS)]
    words = np.array(list(NUMBERS.values()))
    order = np.argsort(-pushes, axis=1)[:, :most]
    return [
        [words[at] for at in top if push[at] > 0] for push, top in zip(pushes, order, strict=True)
    ]
