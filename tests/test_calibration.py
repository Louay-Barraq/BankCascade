"""Temperature scaling and ECE."""

import numpy as np

from cascade.uncertainty.calibration import TemperatureScaler, ece, reliability_bins


def _overconfident(n: int = 4000, k: int = 10, seed: int = 0):
    rng = np.random.default_rng(seed)
    labels = rng.integers(0, k, n)
    true_logits = rng.normal(size=(n, k))
    true_logits[np.arange(n), labels] += 1.5
    return true_logits * 4.0, labels  # ×4 → overconfident


def test_temperature_above_one_reduces_ece() -> None:
    logits, labels = _overconfident()
    raw = ece(TemperatureScaler(1.0).transform(logits), labels)
    ts = TemperatureScaler().fit(logits, labels)
    assert ts.temperature > 1.0
    assert ece(ts.transform(logits), labels) < raw / 2


def test_ece_known_example() -> None:
    # Two items, both predicted with confidence 0.8; one right, one wrong → |0.5-0.8| = 0.3
    probs = np.array([[0.8, 0.2], [0.8, 0.2]])
    labels = np.array([0, 1])
    assert np.isclose(ece(probs, labels, n_bins=10), 0.3)


def test_perfectly_calibrated_is_zero() -> None:
    probs = np.array([[1.0, 0.0], [0.0, 1.0]])
    assert ece(probs, np.array([0, 1])) == 0.0
    bins = reliability_bins(probs, np.array([0, 1]), n_bins=5)
    assert bins["count"].sum() == 2
