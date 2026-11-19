"""Common interface for System 1 classifiers."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol, Self, runtime_checkable

import numpy as np


@runtime_checkable
class Classifier(Protocol):
    """A text classifier producing (N, n_labels) logits."""

    n_labels: int

    def fit(
        self,
        texts: list[str],
        labels: list[int],
        dev_texts: list[str] | None = None,
        dev_labels: list[int] | None = None,
    ) -> None: ...

    def predict_logits(self, texts: list[str]) -> np.ndarray: ...

    def save(self, path: Path) -> None: ...

    @classmethod
    def load(cls, path: Path) -> Self: ...
