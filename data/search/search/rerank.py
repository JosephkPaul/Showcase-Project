"""Reads the question together with each found text and puts the best first.

An embedding model reads the two apart. Reading them together is slower and more exact, so it is
only done for the few texts that the search has already found.
"""

from fastembed.rerank.cross_encoder import TextCrossEncoder

from search.open_models import keep_model


class Reranker:
    def __init__(self, model: str, folder: str):
        files = keep_model(TextCrossEncoder, model, folder)
        self.model = TextCrossEncoder(model, specific_model_path=files)

    def __call__(self, question: str, texts: list[str]) -> list[int]:
        """The rows of `texts`, best first."""
        scores = list(self.model.rerank(question, texts))
        return sorted(range(len(texts)), key=lambda row: -scores[row])
