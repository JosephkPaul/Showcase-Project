"""Turns a question into numbers, with the same small model that made the numbers of the index."""

from fastembed import TextEmbedding

MODEL = "snowflake/snowflake-arctic-embed-s"
# This model was trained with a short instruction in front of every question.
INSTRUCTION = "Represent this sentence for searching relevant passages: "


def question_embedder(folder: str | None = None):
    """`folder` holds the model files. Without it, they are downloaded once and kept in the folder
    that FASTEMBED_CACHE_PATH names."""
    model = TextEmbedding(MODEL, specific_model_path=folder)

    def embed(question: str) -> list[float]:
        numbers = next(iter(model.embed([INSTRUCTION + question])))
        return [float(n) for n in numbers]

    return embed
