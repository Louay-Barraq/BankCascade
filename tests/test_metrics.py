"""Basic metric functions."""

import numpy as np

from cascade.eval.metrics import accuracy, classification_report, macro_f1, topk_accuracy


def test_accuracy_and_topk() -> None:
    y = np.array([0, 1, 2])
    scores = np.array([[0.9, 0.1, 0.0], [0.6, 0.4, 0.0], [0.5, 0.3, 0.2]])
    assert accuracy(y, scores.argmax(1)) == 1 / 3
    assert topk_accuracy(y, scores, 2) == 2 / 3
    assert topk_accuracy(y, scores, 3) == 1.0


def test_macro_f1_perfect_and_report() -> None:
    y = np.array([0, 1, 2])
    assert macro_f1(y, y, n_labels=3) == 1.0
    rep = classification_report(y, np.eye(3), k=1)
    assert rep["accuracy"] == 1.0 and rep["top1_accuracy"] == 1.0 and rep["n"] == 3
