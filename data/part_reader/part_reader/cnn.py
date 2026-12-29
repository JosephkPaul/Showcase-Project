"""A small neural network, trained from zero on complaints.

It turns each word into a list of numbers it learns itself, then slides filters over the text that
react to short phrases such as "went to the floor". The strongest reaction of each filter decides.
"""

import re
import time
from collections import Counter

import numpy as np
import torch
from torch import nn

LENGTH = 120
WORDS = 40_000


class PhraseNetwork(nn.Module):
    def __init__(self, words: int, parts: int, size: int = 128, filters: int = 96):
        super().__init__()
        self.words = nn.Embedding(words, size, padding_idx=0)
        self.phrases = nn.ModuleList(nn.Conv1d(size, filters, width) for width in (1, 2, 3, 4))
        self.decide = nn.Sequential(nn.Dropout(0.4), nn.Linear(4 * filters, parts))

    def forward(self, numbers):
        text = self.words(numbers).transpose(1, 2)
        strongest = [phrase(text).relu().amax(dim=2) for phrase in self.phrases]
        return self.decide(torch.cat(strongest, dim=1))


class CnnModel:
    def __init__(self, epochs: int = 4, batch: int = 256, rate: float = 1e-3):
        self.epochs, self.batch, self.rate = epochs, batch, rate

    def fit(self, texts, parts):
        torch.manual_seed(0)
        split = [_split(text) for text in texts]
        common = Counter(word for words in split for word in set(words)).most_common(WORDS)
        # 0 is empty space and 1 is a word that was never seen in training.
        self.numbers = {word: at for at, (word, seen) in enumerate(common, start=2) if seen > 2}
        inputs = self._encode(split)
        self.classes_, answers = np.unique(np.asarray(parts), return_inverse=True)
        answers = torch.tensor(answers)

        self.network = PhraseNetwork(len(self.numbers) + 2, len(self.classes_))
        optimizer = torch.optim.AdamW(self.network.parameters(), lr=self.rate, weight_decay=0.01)
        loss_of = nn.CrossEntropyLoss(label_smoothing=0.05)
        self.network.train()
        for epoch in range(self.epochs):
            begin, total = time.time(), 0.0
            batches = torch.randperm(len(inputs)).split(self.batch)
            for rows in batches:
                loss = loss_of(self.network(inputs[rows]), answers[rows])
                optimizer.zero_grad()
                loss.backward()
                optimizer.step()
                total += loss.item()
            speed = len(inputs) / (time.time() - begin)
            print(f"epoch {epoch} loss {total / len(batches):.3f} {speed:.0f} texts/s")
        return self

    def predict_proba(self, texts) -> np.ndarray:
        self.network.eval()
        inputs = self._encode([_split(text) for text in texts])
        with torch.inference_mode():
            chances = [self.network(some).softmax(dim=1) for some in inputs.split(1024)]
        return torch.cat(chances).numpy()

    def _encode(self, split) -> torch.Tensor:
        rows = np.zeros((len(split), LENGTH), dtype=np.int64)
        for row, words in zip(rows, split, strict=True):
            known = [self.numbers.get(word, 1) for word in words[:LENGTH]]
            row[: len(known)] = known
        return torch.from_numpy(rows)


def _split(text: str) -> list[str]:
    return re.findall(r"[a-z]+|\d+", text.lower())
