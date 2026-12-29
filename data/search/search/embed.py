"""Turns texts into lists of numbers with a small open model. A normal processor is enough."""

import numpy as np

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
    def __init__(self, model: str):
        from fastembed import TextEmbedding

        self.name = model
        self.model = TextEmbedding(model)
        self.size = self.model.embedding_size

    def texts(self, texts: list[str]) -> np.ndarray:
        return embed(self.model, texts)

    def questions(self, questions: list[str]) -> np.ndarray:
        return self.texts(as_questions(self.name, questions))


def embed_table(table, model: str, parts: int = 32):
    """Many machines share the texts. `table` is a Spark table with `campaign` and `text`."""
    from pyspark import cloudpickle

    from search import embed as this_file

    # The machines do not have this file, so its functions travel with the work.
    cloudpickle.register_pickle_by_value(this_file)

    def one_part(pages):
        embedder = this_file.Embedder(model)
        for page in pages:
            numbers = embedder.texts(page.text.tolist())
            yield page[["campaign"]].assign(embedding=list(numbers))

    shared = table.select("campaign", "text").repartition(parts)
    return shared.mapInPandas(one_part, "campaign STRING, embedding ARRAY<FLOAT>")


def as_questions(model: str, questions: list[str]) -> list[str]:
    start = INSTRUCTION if model.startswith(NEEDS_INSTRUCTION) else ""
    return [start + question for question in questions]


def places(
    questions: np.ndarray, texts: np.ndarray, answers: np.ndarray, allowed: np.ndarray | None = None
) -> np.ndarray:
    """The place of the right text for each question, when every text is compared.

    `answers` holds the row of the right text, `allowed` the texts that a question may find.
    """
    similar = questions @ texts.T
    if allowed is not None:
        similar[~allowed] = -np.inf
    right = similar[np.arange(len(answers)), answers]
    return 1 + (similar > right[:, None]).sum(axis=1)
