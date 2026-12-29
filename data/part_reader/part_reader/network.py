"""The deep learning way: a small pretrained language model, trained further on complaints."""

import time

import numpy as np
import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

BASE = "google/bert_uncased_L-4_H-256_A-4"
LENGTH = 128


class NetworkModel:
    def __init__(self, base: str = BASE, epochs: int = 2, batch: int = 32, rate: float = 1e-4):
        self.base, self.epochs, self.batch, self.rate = base, epochs, batch, rate

    def fit(self, texts, parts):
        torch.manual_seed(0)
        self.classes_, answers = np.unique(np.asarray(parts), return_inverse=True)
        self.tokenizer = AutoTokenizer.from_pretrained(self.base)
        self.network = AutoModelForSequenceClassification.from_pretrained(
            # Safetensors files hold only numbers. The older format can run code when opened.
            self.base,
            num_labels=len(self.classes_),
            use_safetensors=True,
        )
        texts, order = list(texts), np.random.default_rng(0)
        steps = self.epochs * (len(texts) // self.batch + 1)
        optimizer = torch.optim.AdamW(self.network.parameters(), lr=self.rate)
        schedule = torch.optim.lr_scheduler.OneCycleLR(optimizer, self.rate, total_steps=steps)
        self.network.train()
        begin = time.time()
        for epoch in range(self.epochs):
            shuffled = order.permutation(len(texts))
            for step, at in enumerate(range(0, len(texts), self.batch)):
                rows = shuffled[at : at + self.batch]
                output = self.network(
                    **self._encode([texts[row] for row in rows]),
                    labels=torch.tensor(answers[rows]),
                )
                output.loss.backward()
                torch.nn.utils.clip_grad_norm_(self.network.parameters(), 1.0)
                optimizer.step()
                schedule.step()
                optimizer.zero_grad()
                if step % 200 == 0:
                    speed = (epoch * len(texts) + at + len(rows)) / (time.time() - begin)
                    print(f"epoch {epoch} step {step} loss {output.loss:.3f} {speed:.0f}/s")
        return self

    def predict_proba(self, texts) -> np.ndarray:
        self.network.eval()
        texts, chances = list(texts), []
        with torch.inference_mode():
            for at in range(0, len(texts), 256):
                output = self.network(**self._encode(texts[at : at + 256]))
                chances.append(output.logits.softmax(dim=1).numpy())
        return np.concatenate(chances)

    def _encode(self, texts):
        return self.tokenizer(
            texts, truncation=True, max_length=LENGTH, padding=True, return_tensors="pt"
        )
