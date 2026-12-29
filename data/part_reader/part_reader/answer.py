"""What the served model returns: the part, how sure it is, and the next best guesses."""

import mlflow
import numpy as np
import pandas as pd


class PartReader(mlflow.pyfunc.PythonModel):
    def __init__(self, model):
        self.model = model

    def predict(self, context, model_input: pd.DataFrame, params=None) -> pd.DataFrame:
        return best_parts(self.model, model_input["text"])


def best_parts(model, texts) -> pd.DataFrame:
    chances = model.predict_proba(texts)
    order = np.argsort(-chances, axis=1)[:, :3]
    parts = np.asarray(model.classes_)[order]
    return pd.DataFrame(
        {
            "part": parts[:, 0].astype(str),
            "chance": np.take_along_axis(chances, order, axis=1)[:, 0].astype(float).round(3),
            "second": parts[:, 1].astype(str),
            "third": parts[:, 2].astype(str),
        }
    )
