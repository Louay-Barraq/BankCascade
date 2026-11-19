"""Threshold sweep and τ selection (FR-R2, FR-R3). τ is picked on Calibration only."""

from __future__ import annotations

import numpy as np
import pandas as pd

from cascade.config import RoutingConfig


def sweep_thresholds(
    max_prob: np.ndarray, correct: np.ndarray, n_points: int = 101
) -> pd.DataFrame:
    """Coverage and selective accuracy for τ on an even grid in [0, 1]."""
    max_prob, correct = np.asarray(max_prob), np.asarray(correct, dtype=bool)
    rows = []
    for tau in np.linspace(0.0, 1.0, n_points):
        accepted = max_prob >= tau
        n_acc = int(accepted.sum())
        rows.append(
            {
                "tau": float(tau),
                "coverage": float(accepted.mean()) if len(max_prob) else float("nan"),
                "escalation_rate": float(1 - accepted.mean()) if len(max_prob) else float("nan"),
                "selective_accuracy": float(correct[accepted].mean()) if n_acc else float("nan"),
                "n_accepted": n_acc,
            }
        )
    return pd.DataFrame(rows)


def tau_for_escalation(max_prob: np.ndarray, target_rate: float) -> float:
    """Smallest τ whose escalation rate (share with max_prob < τ) is ≤ ``target_rate``.

    That is the largest observed confidence value v with mean(max_prob < v) ≤ target.
    """
    values = np.unique(np.asarray(max_prob))  # sorted ascending
    if target_rate <= 0:
        return float(values[0])
    below = np.searchsorted(np.sort(max_prob), values, side="left") / len(max_prob)
    ok = values[below <= target_rate]
    return float(ok[-1])


def tau_for_accuracy(max_prob: np.ndarray, correct: np.ndarray, target_accuracy: float) -> float:
    """Smallest τ (among observed confidences) with selective accuracy ≥ target.

    Falls back to accepting nothing (τ just above the max confidence) if unreachable.
    """
    max_prob, correct = np.asarray(max_prob), np.asarray(correct, dtype=bool)
    order = np.argsort(-max_prob, kind="stable")
    conf_sorted, corr_sorted = max_prob[order], correct[order]
    cum_acc = np.cumsum(corr_sorted) / np.arange(1, len(order) + 1)
    # Accepting the top-i items corresponds to τ = conf_sorted[i-1] (ties included below).
    for tau in np.unique(conf_sorted):  # ascending → smallest τ first
        acc = cum_acc[np.searchsorted(-conf_sorted, -tau, side="right") - 1]
        if acc >= target_accuracy:
            return float(tau)
    return float(np.nextafter(conf_sorted[0], np.inf))


def pick_tau(max_prob: np.ndarray, correct: np.ndarray, cfg: RoutingConfig) -> float:
    """Choose τ according to ``routing.mode`` (call with Calibration data only)."""
    if cfg.mode == "target_escalation":
        return tau_for_escalation(max_prob, cfg.target_escalation_rate)
    return tau_for_accuracy(max_prob, correct, cfg.target_selective_accuracy)
