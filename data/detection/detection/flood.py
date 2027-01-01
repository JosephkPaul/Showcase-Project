"""Somebody files false complaints about the car of a rival. How many put it on the list?"""

import dataclasses

import numpy as np
import pandas as pd

from detection.compare import months_of, ways_to_rank
from detection.history import History
from detection.replay import candidates

NUMBERS = (5, 10, 20, 30, 50, 100)
VICTIMS = 300


def healthy(history: History, month: int) -> np.ndarray:
    """Parts of new cars with few complaints and no recall. An attacker would choose one of them."""
    complaints = history.window("complaints", month, 12)
    age = history.months[month].year - history.cells.model_year
    few = (complaints >= 1) & (complaints <= 5)
    return np.flatnonzero(few & (age <= 3) & (history.recall > month))


def with_false_complaints(history: History, cells: np.ndarray, month: int, number: int) -> History:
    """The same world, but each of these parts has so many more complaints in this month."""
    complaints = history.counts["complaints"].copy()
    complaints[cells, month] += number
    return dataclasses.replace(history, counts=history.counts | {"complaints": complaints})


def fooled(history: History, year: int, per_month: int = 20) -> pd.DataFrame:
    """For each way to rank: the share of healthy parts that would get on the list."""
    months = months_of(history, year)
    ways = ways_to_rank(history, months.start)
    rng, found = np.random.default_rng(0), []
    for month in months[::2]:
        cells = healthy(history, month)
        cells = rng.choice(cells, min(VICTIMS, len(cells)), replace=False)
        others = candidates(history, month)
        others[cells] = False
        for number in NUMBERS:
            now = with_false_complaints(history, cells, month, number)
            for way in ("surge", "model", "simpler"):
                score = ways[way](now, month)
                last_place = np.sort(score[others])[-per_month]
                listed = candidates(now, month)[cells] & (score[cells] > last_place)
                found.append((way, number, listed.mean()))
    shares = pd.DataFrame(found, columns=["way", "false complaints", "on the list"])
    return shares.pivot_table(index="false complaints", columns="way", values="on the list")
