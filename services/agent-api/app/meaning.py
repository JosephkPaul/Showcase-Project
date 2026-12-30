"""Turns the failure of a case into numbers, so that the database can find similar cases."""

from functools import cache

from fastembed import TextEmbedding

MODEL = "snowflake/snowflake-arctic-embed-s"


@cache
def _model() -> TextEmbedding:
    return TextEmbedding(MODEL)


def embed(failure: str) -> list[float]:
    return [float(number) for number in next(iter(_model().embed([failure])))]
