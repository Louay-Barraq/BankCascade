"""Temperature scaling, ECE and reliability-diagram data (FR-U2, TECHNICAL_SPEC §6.2).

Fit on the Calibration split only.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar

from cascade.uncertainty.features import softmax

T_BOUNDS = (0.05, 10.0)


def nll(logits: np.ndarray, labels: np.ndarray, temperature: float = 1.0) -> float:
    """Mean negative log-likelihood of ``softmax(logits / T)``."""
    p = softmax(logits, temperature)
    return float(-np.log(p[np.arange(len(labels)), labels] + 1e-12).mean())


@dataclass
class TemperatureScaler:
    """Single-parameter calibration: ``p = softmax(logits / T)``."""

    temperature: float = 1.0

    def fit(self, logits: np.ndarray, labels: np.ndarray) -> TemperatureScaler:
        """Minimise NLL over T in ``T_BOUNDS`` (bounded scalar search)."""
        labels = np.asarray(labels)
        res = minimize_scalar(lambda t: nll(logits, labels, t), bounds=T_BOUNDS, method="bounded")
        self.temperature = float(res.x)
        return self

    def transform(self, logits: np.ndarray) -> np.ndarray:
        """Calibrated probabilities."""
        return softmax(logits, self.temperature)


def reliability_bins(probs: np.ndarray, labels: np.ndarray, n_bins: int = 15) -> pd.DataFrame:
    """Per-bin mean confidence, accuracy and count (equal-width bins on max-prob)."""
    conf = probs.max(axis=1)
    correct = probs.argmax(axis=1) == np.asarray(labels)
    edges = np.linspace(0.0, 1.0, n_bins + 1)
    # bin i holds (edges[i], edges[i+1]]; confidence 0 goes to bin 0
    idx = np.clip(np.searchsorted(edges, conf, side="left") - 1, 0, n_bins - 1)
    rows = []
    for b in range(n_bins):
        mask = idx == b
        n = int(mask.sum())
        rows.append(
            {
                "bin_lower": edges[b],
                "bin_upper": edges[b + 1],
                "confidence": float(conf[mask].mean()) if n else float("nan"),
                "accuracy": float(correct[mask].mean()) if n else float("nan"),
                "count": n,
            }
        )
    return pd.DataFrame(rows)


def ece(probs: np.ndarray, labels: np.ndarray, n_bins: int = 15) -> float:
    """Expected Calibration Error: Σ_b |acc_b − conf_b| · n_b / N."""
    bins = reliability_bins(probs, labels, n_bins)
    filled = bins[bins["count"] > 0]
    n = filled["count"].sum()
    if n == 0:
        return float("nan")
    gap = (filled["accuracy"] - filled["confidence"]).abs()
    return float((gap * filled["count"]).sum() / n)
