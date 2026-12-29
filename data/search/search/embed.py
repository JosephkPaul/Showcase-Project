"""Turns texts into lists of numbers with a small open model. A normal processor is enough."""

import numpy as np
from fastembed import TextEmbedding

from search.open_models import keep_model

# These models were trained with a short instruction in front of every question.
INSTRUCTION = "Represent this sentence for searching relevant passages: "
NEEDS_INSTRUCTION = ("BAAI/bge-", "snowflake/snowflake-arctic-embed-")


def embed(model, texts: list[str]) -> np.ndarray:
    # Texts of similar length go together, because short ones are filled up to the longest.
    order = np.argsort([len(text) for text in texts], kind="stable")
    done = np.array(list(model.embed([texts[i] for i in order], batch_size=32)), dtype=np.float32)
    numbers = np.empty_like(done)
    numbers[order] = done
    # Length 1, so that a simple product tells how similar two texts are.
    return numbers / np.linalg.norm(numbers, axis=1, keepdims=True)


class Embedder:
    def __init__(self, model: str, folder: str):
        files = keep_model(TextEmbedding, model, folder)
        self.name = model
        self.model = TextEmbedding(model, specific_model_path=files)
        self.size = self.model.embedding_size

    def texts(self, texts: list[str]) -> np.ndarray:
        return embed(self.model, texts)

    def questions(self, questions: list[str]) -> np.ndarray:
        return self.texts(as_questions(self.name, questions))


def as_questions(model: str, questions: list[str]) -> list[str]:
    start = INSTRUCTION if model.startswith(NEEDS_INSTRUCTION) else ""
    return [start + question for question in questions]


def compare_with_all(
    questions, texts, answers, allowed, same_part
) -> tuple[np.ndarray, np.ndarray]:
    """Compares every question with every text that it may find.

    `answers` holds the row of the right text. Returns its place, and how many of the first five
    are about the same part.
    """
    similar = np.where(allowed, questions @ texts.T, -np.inf)
    order = np.argsort(-similar, axis=1, kind="stable")
    place = (order == answers[:, None]).argmax(axis=1) + 1
    return place, np.take_along_axis(same_part, order[:, :5], axis=1).mean(axis=1)
