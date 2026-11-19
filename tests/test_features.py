"""Uncertainty features on hand-made distributions."""

import numpy as np

from cascade.uncertainty.features import compute_features, softmax


def test_softmax_rows_sum_to_one_and_temperature_flattens() -> None:
    logits = np.array([[2.0, 1.0, 0.0]])
    p1, p2 = softmax(logits), softmax(logits, temperature=2.0)
    assert np.allclose(p1.sum(1), 1)
    assert p2.max() < p1.max()


def test_margin_entropy_topk() -> None:
    logits = np.log(np.array([[0.7, 0.2, 0.1], [1 / 3, 1 / 3, 1 / 3]]))
    f = compute_features(logits, k=2)
    assert np.allclose(f.max_prob, [0.7, 1 / 3])
    assert np.allclose(f.margin, [0.5, 0.0])
    assert np.isclose(f.entropy[1], np.log(3))
    assert f.entropy[0] < f.entropy[1]
    assert f.topk[0].tolist() == [0, 1]
