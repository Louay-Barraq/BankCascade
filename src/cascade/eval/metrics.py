"""Metric functions (EXPERIMENTS.md §4). Cascade-level metrics are added in T2.8."""

from __future__ import annotations

import numpy as np
from sklearn.metrics import f1_score


def accuracy(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    """Fraction correct; NaN for empty input."""
    y_true, y_pred = np.asarray(y_true), np.asarray(y_pred)
    return float((y_true == y_pred).mean()) if len(y_true) else float("nan")


def macro_f1(y_true: np.ndarray, y_pred: np.ndarray, n_labels: int = 77) -> float:
    """Mean F1 over all ``n_labels`` classes (absent classes count as 0)."""
    return float(
        f1_score(y_true, y_pred, labels=list(range(n_labels)), average="macro", zero_division=0)
    )


def topk_labels(scores: np.ndarray, k: int) -> np.ndarray:
    """(N, k) label ids ordered by decreasing score (ties broken by lower id)."""
    return np.argsort(-scores, axis=1, kind="stable")[:, :k]


def topk_accuracy(y_true: np.ndarray, scores: np.ndarray, k: int) -> float:
    """Fraction of items whose gold label is among the top-k scores (top-k recall)."""
    y_true = np.asarray(y_true)
    if not len(y_true):
        return float("nan")
    return float((topk_labels(scores, k) == y_true[:, None]).any(axis=1).mean())


def classification_report(y_true: np.ndarray, scores: np.ndarray, k: int = 5) -> dict[str, float]:
    """Accuracy, macro-F1 and top-k accuracy for one model on one split."""
    pred = scores.argmax(axis=1)
    return {
        "accuracy": accuracy(y_true, pred),
        "macro_f1": macro_f1(y_true, pred, scores.shape[1]),
        f"top{k}_accuracy": topk_accuracy(y_true, scores, k),
        "n": int(len(y_true)),
    }


def _rate(mask: np.ndarray) -> float:
    return float(mask.mean()) if len(mask) else float("nan")


def _acc_on(frame_label: np.ndarray, gold: np.ndarray, mask: np.ndarray) -> float:
    return float((frame_label[mask] == gold[mask]).mean()) if mask.any() else float("nan")


def cascade_metrics(frame, n_labels: int = 77) -> dict[str, float]:
    """All cascade metrics from a decisions frame with a ``gold`` column.

    Deferred (HUMAN) items are never counted correct in the main metric (golden rule 3);
    the oracle-human variant is reported separately and labelled as such.
    """
    gold = frame["gold"].to_numpy()
    route = frame["route"].to_numpy()
    label = frame["label"].fillna(-1).astype(int).to_numpy()
    s1_label = frame["s1_label"].to_numpy()
    llm_label = frame["llm_label"].fillna(-1).astype(int).to_numpy()

    is_s1, is_llm, is_human = route == "s1", route == "llm", route == "human"
    decided = is_s1 | is_llm
    escalated = ~is_s1
    llm_answered = escalated & (llm_label >= 0)

    strict_pred = np.where(decided, label, -1)  # deferred = wrong
    oracle_pred = np.where(is_human, gold, label)

    latency = frame["latency_ms"].to_numpy()
    out = {
        "n": int(len(frame)),
        "accuracy_decided": _acc_on(label, gold, decided),
        "accuracy_deferred_wrong": float((strict_pred == gold).mean()) if len(gold) else np.nan,
        "accuracy_oracle_human": float((oracle_pred == gold).mean()) if len(gold) else np.nan,
        "macro_f1_deferred_wrong": macro_f1(gold, strict_pred, n_labels),
        "macro_f1_decided": macro_f1(gold[decided], label[decided], n_labels)
        if decided.any()
        else float("nan"),
        "s1_coverage": _rate(is_s1),
        "escalation_rate": _rate(escalated),
        "llm_decided_rate": _rate(is_llm),
        "deferral_rate": _rate(is_human),
        "automated_coverage": 1.0 - _rate(is_human),
        "s1_accuracy_accepted": _acc_on(s1_label, gold, is_s1),
        "s1_accuracy_escalated": _acc_on(s1_label, gold, escalated),
        "llm_accuracy_escalated": _acc_on(llm_label, gold, llm_answered),
        "llm_accuracy_decided": _acc_on(label, gold, is_llm),
        "latency_mean_ms": float(latency.mean()) if len(latency) else float("nan"),
        "latency_p95_ms": float(np.percentile(latency, 95)) if len(latency) else float("nan"),
        "cost_per_1k_usd": float(1000 * frame["est_cost_usd"].mean()) if len(frame) else np.nan,
    }
    if "llm_valid" in frame:
        calls = frame.loc[escalated, "llm_valid"].dropna().astype(bool)
        out["llm_invalid_rate"] = float((~calls).mean()) if len(calls) else float("nan")
    for r, mask in (("s1", is_s1), ("llm", is_llm), ("human", is_human)):
        out[f"latency_mean_ms_{r}"] = float(latency[mask].mean()) if mask.any() else float("nan")
    return out


def cost_saving(cost_cascade: float, cost_llm_only: float) -> float:
    """1 − cost(cascade) / cost(LLM only)."""
    return float(1.0 - cost_cascade / cost_llm_only) if cost_llm_only > 0 else float("nan")
