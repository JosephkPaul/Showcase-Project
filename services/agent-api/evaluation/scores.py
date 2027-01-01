"""Numbers that say how good the drafts are."""

import numpy as np
import pandas as pd


def separation(chance, recalled) -> float:
    """Pick a warning with a recall and one without. How often does the first one get the higher
    chance? 0.5 is a coin toss, 1.0 is perfect. Also known as the area under the ROC curve."""
    chance, recalled = np.asarray(chance, float), np.asarray(recalled, bool)
    yes, no = chance[recalled][:, None], chance[~recalled][None, :]
    return float((yes > no).mean() + (yes == no).mean() / 2) if yes.size and no.size else np.nan


def summary(results: pd.DataFrame) -> dict:
    done = results[results.error.isna()]
    guess = {"separation": separation(done.chance, done.recalled)} if "chance" in done else {}
    return guess | {
        "finished": len(done) / len(results),
        "first_draft_clean": float((done.first_problems == 0).mean()),
        "first_draft_proven": float((done.first_unsaid.map(len) == 0).mean()),
        "marked_at_the_end": float((done.unsaid.map(len) > 0).mean()),
        "doubts": float(done.doubts.map(len).mean()),
        "doubts_refused": float(done.refused.map(len).mean()),
        "quotes": float(done.quotes.mean()),
        "set_aside": float(done.aside.mean()),
        "calls": float(done.calls.mean()),
        "tokens": float(done.tokens.mean()),
        "seconds": float(done.seconds.median()),
        "dollars": float(done.dollars.mean()),
    }


def difference(new: pd.DataFrame, old: pd.DataFrame, rounds: int = 2000) -> tuple[float, float]:
    """The 95% range of the difference in separation, on the same warnings."""
    both = new.assign(chance_old=old.chance).dropna(subset=["chance", "chance_old"])
    rng, gains = np.random.default_rng(0), []
    recalled = np.flatnonzero(both.recalled)
    others = np.flatnonzero(~both.recalled)
    for _ in range(rounds):
        draw = np.concatenate(
            [rng.choice(recalled, recalled.size), rng.choice(others, others.size)]
        )
        some = both.iloc[draw]
        gains.append(
            separation(some.chance, some.recalled) - separation(some.chance_old, some.recalled)
        )
    return float(np.quantile(gains, 0.025)), float(np.quantile(gains, 0.975))
