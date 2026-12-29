"""How good are the answers?"""

import numpy as np
from sklearn.metrics import f1_score


def judge(chances: np.ndarray, classes: np.ndarray, parts) -> dict[str, float]:
    """Accuracy follows the common parts. Macro F1 gives a rare part the same weight."""
    parts = np.asarray(parts)
    best = np.argsort(-chances, axis=1)
    answer = classes[best[:, 0]]
    sure = chances.max(axis=1) >= 0.8
    return {
        "accuracy": float((answer == parts).mean()),
        "in_top_3": float((classes[best[:, :3]] == parts[:, None]).any(axis=1).mean()),
        "macro_f1": float(f1_score(parts, answer, average="macro", zero_division=0)),
        "share_sure": float(sure.mean()),
        "accuracy_when_sure": float((answer == parts)[sure].mean()) if sure.any() else 0.0,
    }
