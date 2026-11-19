"""Uncertainty features from logits (FR-U1, TECHNICAL_SPEC §6.1)."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

_EPS = 1e-12


def softmax(logits: np.ndarray, temperature: float = 1.0) -> np.ndarray:
    """Numerically stable row-wise softmax of ``logits / temperature``."""
    if temperature <= 0:
        raise ValueError("temperature must be > 0")
    z = np.asarray(logits, dtype=np.float64) / temperature
    z = z - z.max(axis=1, keepdims=True)
    e = np.exp(z)
    return e / e.sum(axis=1, keepdims=True)


@dataclass
class Features:
    """Per-item uncertainty features (all arrays of length N, ``topk`` is (N, k))."""

    probs: np.ndarray
    pred: np.ndarray
    max_prob: np.ndarray
    margin: np.ndarray
    entropy: np.ndarray
    topk: np.ndarray


def compute_features(logits: np.ndarray, temperature: float = 1.0, k: int = 5) -> Features:
    """max-prob, top1−top2 margin, entropy (nats) and top-k label ids."""
    p = softmax(logits, temperature)
    order = np.argsort(-p, axis=1, kind="stable")
    sorted_p = np.take_along_axis(p, order, axis=1)
    return Features(
        probs=p,
        pred=order[:, 0],
        max_prob=sorted_p[:, 0],
        margin=sorted_p[:, 0] - sorted_p[:, 1],
        entropy=-(p * np.log(p + _EPS)).sum(axis=1),
        topk=order[:, :k],
    )
