"""Turns the failure of a case into numbers, so that the database can find similar cases."""

import os
from functools import cache

from fastembed import TextEmbedding

MODEL = "snowflake/snowflake-arctic-embed-s"


@cache
def _model() -> TextEmbedding:
    # The image brings the model along. Without this folder, it is downloaded once.
    return TextEmbedding(MODEL, specific_model_path=os.environ.get("EMBEDDING_MODEL_FOLDER"))


def embed(failure: str) -> list[float]:
    return [float(number) for number in next(iter(_model().embed([failure])))]
