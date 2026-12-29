"""Compares ways to rank the cells. Every way gets the same months and the same number of alerts."""

import numpy as np
import pandas as pd
from scipy.stats import rankdata

from detection.history import History
from detection.model import HORIZON, RECALL_HISTORY, examples, features, line, trees
from detection.replay import evaluate, replay
from detection.scores import cautious_ratio, expected, fit_priors, surge


def ways_to_rank(history: History, start: int) -> dict:
    """Everything a way learns, it learns from answers that were complete before `start`."""
    training = range(14, start - HORIZON)
    priors = fit_priors(history, start - 1)
    rows, answers = examples(history, training, priors)
    every = list(rows)
    plain = [name for name in every if name not in RECALL_HISTORY]
    choices = {
        "trees 15, plain": (trees(15, 50, 200, 0.05), plain),
        "trees 6, plain": (trees(), plain),
        "trees 6, all": (trees(), every),
        "trees 3, plain": (trees(3), plain),
        "line, plain": (line(plain), plain),
        "line, all": (line(every), every),
    }
    for model, columns in choices.values():
        model.fit(rows[columns], answers)

    def learned(name):
        model, columns = choices[name]
        return lambda h, m: model.predict_proba(features(h, m, priors)[columns])[:, 1]

    def both(h, m):
        return sum(rankdata(learned(name)(h, m)) for name in ("trees 6, plain", "line, plain"))

    rng = np.random.default_rng(0)
    return {
        "chance": lambda h, m: rng.random(len(h.cells)),
        "count": lambda h, m: h.window("complaints", m, 12),
        "recent count": lambda h, m: h.window("complaints", m, 3),
        "growth": lambda h, m: h.window("complaints", m, 3) * 4 - h.window("complaints", m, 12),
        "cautious ratio": lambda h, m: cautious_ratio(
            h.window("complaints", m, 12), expected(h, m), priors.mix
        ),
        "surge": lambda h, m: surge(h, m, priors.past),
        **{name: learned(name) for name in choices},
        "trees and line": both,
    }


def compare(history: History, years: list[int], per_month: int = 20) -> pd.DataFrame:
    last_label = len(history.months) - 1 - HORIZON
    results = []
    for year in years:
        start = (pd.Period(f"{year}-01", "M") - history.months[0]).n
        months = range(start, min(start + 12, last_label + 1))
        for name, score in ways_to_rank(history, start).items():
            alerts = replay(history, score, months, per_month)
            results.append({"year": year, "way": name, **evaluate(alerts, history, months)})
    return pd.DataFrame(results).sort_values(["way", "year"])
