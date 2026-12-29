"""How good is a search? Every question gets a score between 0 and 1 in each measure."""

import numpy as np
import pandas as pd

# The measure that decides. One vehicle has only a few recalls, so there the top 5 is easy and first
# place counts. Among other vehicles there is no single right recall, only the same kind of failure.
DECIDES = {"anywhere": "in_top_5", "this vehicle": "first", "other vehicles": "same_part"}


def scores(tried: pd.DataFrame, where: str) -> pd.DataFrame:
    if where == "other vehicles":
        return tried[["same_part"]]
    place = tried.place
    measures = {
        "first": place == 1,
        "in_top_5": place <= 5,
        "in_top_10": place <= 10,
        # 1 for the first place, 1/2 for the second and so on. 0 if it is not in the list.
        "mean_reciprocal_rank": 1 / place,
    }
    return pd.DataFrame(measures).astype(float)


def judge(tried: pd.DataFrame, where: str) -> dict[str, float]:
    times = {
        "typical_seconds": float(tried.seconds.median()),
        "slow_seconds": float(tried.seconds.quantile(0.95)),
    }
    return scores(tried, where).mean().to_dict() | times


def gain(
    new: pd.DataFrame, old: pd.DataFrame, where: str, rounds: int = 2000
) -> tuple[float, float]:
    """The 95% range of the gain in the measure that decides.

    Both searched for the same questions. Questions about one recall are alike, so they are
    drawn together.
    """
    measure = DECIDES[where]
    difference = (scores(new, where)[measure] - scores(old, where)[measure]).to_numpy()
    recall = pd.factorize(new.answer)[0]
    rng = np.random.default_rng(0)
    times = rng.poisson(1, (rounds, recall.max() + 1))[:, recall]
    low, high = np.quantile(times @ difference / times.sum(axis=1), [0.025, 0.975])
    return float(low), float(high)
