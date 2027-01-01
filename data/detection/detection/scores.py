"""How unusual is the number of complaints about one part of one vehicle?

The obvious answer is complaints for every vehicle built. NHTSA publishes how many were built, but
half a year late and under other names, and in the replay it did not find more recalls (decision
29). So complaints are compared with each other, as drug safety agencies do it. If 5% of all
complaints are about steering, a vehicle with 200 complaints should have about 10 about steering.
"""

from dataclasses import dataclass

import numpy as np
from scipy.optimize import minimize
from scipy.stats import gamma, nbinom

from detection.history import VEHICLE, History


def expected(history: History, month: int, length: int = 12) -> np.ndarray:
    """Complaints this cell would have if the vehicle had the same mix of problems as the others.

    Old cars have other problems than new ones, so vehicles are compared within their age group.
    """
    counts = history.window("complaints", month, length).astype(float)
    age = history.months[month].year - history.cells.model_year.to_numpy(dtype=float)
    age_group = np.digitize(age, [3, 7, 12])

    vehicle = history.group(*VEHICLE)
    part = history.group("component_group")
    per_vehicle = np.bincount(vehicle, counts)[vehicle]
    stratum = age_group * (part.max() + 1) + part
    per_part = np.bincount(stratum, counts)[stratum]
    per_age = np.bincount(age_group, counts)[age_group]
    return np.divide(per_vehicle * per_part, per_age, out=np.zeros_like(counts), where=per_age > 0)


def fit_prior(observed: np.ndarray, expectation: np.ndarray) -> tuple[float, float]:
    """How much do true rates vary between vehicles? Learned from all cells together."""
    use = expectation > 0
    n, e = observed[use], expectation[use]

    def loss(log_parameters):
        shape, rate = np.exp(log_parameters)
        return -nbinom.logpmf(n, shape, rate / (rate + e)).sum()

    shape, rate = np.exp(minimize(loss, x0=[0.0, 0.0], method="Nelder-Mead").x)
    return float(shape), float(rate)


def cautious_ratio(
    observed: np.ndarray, expectation: np.ndarray, prior: tuple[float, float]
) -> np.ndarray:
    """Observed against expected, at the low end of the plausible range.

    Three complaints where one was expected could be luck, 300 where 100 were expected could not.
    Both have a ratio of 3, but only the second keeps a value close to 3 here.
    """
    shape, rate = prior
    return gamma.ppf(0.05, shape + observed, scale=1 / (rate + expectation))


def surge(history: History, month: int, prior: tuple[float, float]) -> np.ndarray:
    """The last three months against the cell's own year before them, with the same caution."""
    recent = history.window("complaints", month, 3).astype(float)
    return cautious_ratio(recent, own_past(history, month), prior)


def own_past(history: History, month: int) -> np.ndarray:
    """Complaints in a normal three months, judged by the year before them.

    The half complaint keeps cells without a past from having an expectation of zero.
    """
    earlier = history.window("complaints", month, 15) - history.window("complaints", month, 3)
    return (earlier + 0.5) / 4


@dataclass(frozen=True)
class Priors:
    mix: tuple[float, float]
    past: tuple[float, float]


def fit_priors(history: History, month: int) -> Priors:
    year = history.window("complaints", month, 12)
    recent = history.window("complaints", month, 3)
    return Priors(
        mix=fit_prior(year, expected(history, month)),
        past=fit_prior(recent, own_past(history, month)),
    )
