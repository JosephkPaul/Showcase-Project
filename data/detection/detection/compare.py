"""Compares ways to rank the cells. Every way gets the same months and the same number of alerts."""

import numpy as np
import pandas as pd

from detection.history import History
from detection.model import HORIZON, features, train
from detection.replay import evaluate, replay
from detection.scores import cautious_ratio, expected, fit_prior


def compare(history: History, years: list[int], per_month: int = 20) -> pd.DataFrame:
    first = history.months[0]
    last_label = len(history.months) - 1 - HORIZON
    results = []
    for year in years:
        start = (pd.Period(f"{year}-01", "M") - first).n
        months = range(start, min(start + 12, last_label + 1))
        # The answers for the training months were complete before the first test month.
        training = range(11, start - HORIZON)
        prior = fit_prior(
            history.window("complaints", training.stop - 1, 12),
            expected(history, training.stop - 1),
        )
        model = train(history, training, prior)
        rng = np.random.default_rng(0)

        def ratio(h, m, prior=prior):
            return cautious_ratio(h.window("complaints", m, 12), expected(h, m), prior)

        def learned(h, m, model=model, prior=prior):
            return model.predict_proba(features(h, m, prior))[:, 1]

        ways = {
            "chance": lambda h, m, rng=rng: rng.random(len(h.cells)),
            "count": lambda h, m: h.window("complaints", m, 12),
            "growth": lambda h, m: h.window("complaints", m, 3) * 4 - h.window("complaints", m, 12),
            "cautious ratio": ratio,
            "model": learned,
        }
        for name, score in ways.items():
            alerts = replay(history, score, months, per_month)
            results.append({"year": year, "way": name, **evaluate(alerts, history, months)})
    return pd.DataFrame(results)
