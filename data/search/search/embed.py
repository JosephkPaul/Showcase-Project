"""Turns texts into lists of numbers with a small open model. A normal processor is enough."""

import shutil
from pathlib import Path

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


def keep_model(model: str, folder: str) -> str:
    """Downloads an open model once and keeps a copy, so later runs do not depend on the internet.

    Returns the folder with the files of this model.
    """
    copy = Path(folder) / model.replace("/", "--")
    if not (copy / "complete").exists():
        from fastembed import TextEmbedding

        copy_files(Path(TextEmbedding(model).model._model_dir), copy)
        (copy / "complete").touch()
    return str(copy)


def copy_files(source: Path, target: Path):
    # Contents only, because storage in the cloud knows no links and no file permissions.
    for file in source.rglob("*"):
        if file.is_file():
            place = target / file.relative_to(source)
            place.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(file, place)


class Embedder:
    def __init__(self, model: str, files: str | None = None):
        """`files` is the folder from `keep_model`. Without it, the model is downloaded."""
        from fastembed import TextEmbedding

        self.name = model
        self.model = TextEmbedding(model, specific_model_path=files)
        self.size = self.model.embedding_size

    def texts(self, texts: list[str]) -> np.ndarray:
        return embed(self.model, texts)

    def questions(self, questions: list[str]) -> np.ndarray:
        return self.texts(as_questions(self.name, questions))


def embed_table(table, model: str, files: str, parts: int = 32):
    """Many machines share the texts. `table` is a Spark table with `campaign` and `text`.

    These machines have no internet, so they read the model from `files`.
    """
    from pyspark import cloudpickle

    from search import embed as this_file

    # The machines do not have this file, so its functions travel with the work.
    cloudpickle.register_pickle_by_value(this_file)

    def one_part(pages):
        embedder = this_file.Embedder(model, files)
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
