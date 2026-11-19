"""Baseline A: TF-IDF + logistic regression (FR-S1)."""

from __future__ import annotations

from pathlib import Path
from typing import Self

import joblib
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

from cascade.config import TfidfConfig

MISSING_CLASS_LOGIT = -1e4  # for labels absent from the training data


class TfidfClassifier:
    """TF-IDF bigrams + multinomial logistic regression; logits = decision_function."""

    def __init__(self, cfg: TfidfConfig, n_labels: int, seed: int = 42) -> None:
        self.n_labels = n_labels
        self.pipeline = Pipeline(
            [
                (
                    "tfidf",
                    TfidfVectorizer(
                        ngram_range=(1, cfg.ngram_max), min_df=cfg.min_df, sublinear_tf=True
                    ),
                ),
                ("lr", LogisticRegression(C=cfg.C, max_iter=cfg.max_iter, random_state=seed)),
            ]
        )

    def fit(
        self,
        texts: list[str],
        labels: list[int],
        dev_texts: list[str] | None = None,
        dev_labels: list[int] | None = None,
    ) -> None:
        """Fit on Train (the dev slice is unused: no early stopping for LR)."""
        self.pipeline.fit(texts, labels)

    def predict_logits(self, texts: list[str]) -> np.ndarray:
        """(N, n_labels) scores; columns follow label ids even if a class was unseen."""
        scores = self.pipeline.decision_function(texts)
        out = np.full((len(texts), self.n_labels), MISSING_CLASS_LOGIT, dtype=np.float64)
        out[:, self.pipeline.classes_] = scores
        return out

    def save(self, path: Path) -> None:
        path.mkdir(parents=True, exist_ok=True)
        joblib.dump(self, path / "tfidf.joblib")

    @classmethod
    def load(cls, path: Path) -> Self:
        obj = joblib.load(path / "tfidf.joblib")
        assert isinstance(obj, cls)
        return obj
