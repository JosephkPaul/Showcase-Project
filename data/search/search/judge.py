"""How good is a search? Looks at the place of the right recall in the list."""

import numpy as np
import pandas as pd


def judge(tried: pd.DataFrame) -> dict[str, float]:
    place = tried.place.to_numpy()
    return {
        "first": float((place == 1).mean()),
        "in_top_5": float((place <= 5).mean()),
        "in_top_10": float((place <= 10).mean()),
        # 1 for the first place, 1/2 for the second and so on. 0 if it is not in the list.
        "mean_reciprocal_rank": float((1 / place).mean()),
        "typical_seconds": float(tried.seconds.median()),
        "slow_seconds": float(tried.seconds.quantile(0.95)),
    }


def gain(new: pd.DataFrame, old: pd.DataFrame, rounds: int = 2000) -> tuple[float, float]:
    """The 95% range of the gain in "right recall in the top 5".

    Both searched for the same questions. Questions about one recall are alike, so they are
    drawn together.
    """
    difference = (new.place <= 5).to_numpy(float) - (old.place <= 5).to_numpy(float)
    recall = pd.factorize(new.answer)[0]
    rng = np.random.default_rng(0)
    times = rng.poisson(1, (rounds, recall.max() + 1))[:, recall]
    low, high = np.quantile(times @ difference / times.sum(axis=1), [0.025, 0.975])
    return float(low), float(high)
