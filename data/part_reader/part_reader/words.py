"""The simple way: which words and word pairs belong to which part?"""

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import SGDClassifier
from sklearn.pipeline import make_pipeline


def word_model():
    return make_pipeline(
        TfidfVectorizer(
            ngram_range=(1, 2), min_df=5, max_features=200_000, sublinear_tf=True, dtype=np.float32
        ),
        SGDClassifier(loss="log_loss", alpha=2e-6, random_state=0, n_jobs=-1),
    )
