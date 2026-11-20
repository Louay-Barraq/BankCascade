"""Build / load System 1 models by name, and measure CPU latency (FR-S3)."""

from __future__ import annotations

from pathlib import Path

import numpy as np

from cascade.config import Config
from cascade.models.base import Classifier
from cascade.utils import Timer

N_LABELS = 77
TRANSFORMER_MODELS = ("distilbert", "roberta", "deberta")


def model_dir(cfg: Config, model_name: str, tag: str) -> Path:
    """``artifacts/models/<model>_<tag>`` — tag is usually the splits folder name (+ round)."""
    return Path(cfg.paths.artifacts_dir) / "models" / f"{model_name}_{tag}"


def build_model(cfg: Config, model_name: str | None = None) -> Classifier:
    """Fresh, untrained System 1 model."""
    name = model_name or cfg.s1.model
    if name == "tfidf":
        from cascade.models.tfidf import TfidfClassifier

        return TfidfClassifier(cfg.tfidf, N_LABELS, cfg.seed)
    if name in TRANSFORMER_MODELS:  # all fine-tuned from cfg.s1.pretrained
        from cascade.models.transformer import TransformerClassifier

        return TransformerClassifier(cfg.s1, N_LABELS, cfg.seed)
    raise ValueError(f"Unknown S1 model {name!r}")


def load_model(path: Path, model_name: str) -> Classifier:
    """Load a saved System 1 model."""
    if model_name == "tfidf":
        from cascade.models.tfidf import TfidfClassifier

        return TfidfClassifier.load(path)
    from cascade.models.transformer import TransformerClassifier

    return TransformerClassifier.load(path)


def measure_latency(model: Classifier, texts: list[str]) -> dict[str, float]:
    """Per-item latency at batch size 1 (ms): mean and p95. Moves torch models to CPU."""
    to = getattr(model, "to", None)
    previous = getattr(model, "device", None)
    if callable(to):
        to("cpu")
    if texts:
        model.predict_logits(texts[:1])  # warm-up
    times = []
    for text in texts:
        with Timer() as t:
            model.predict_logits([text])
        times.append(t.elapsed_ms)
    if callable(to) and previous is not None:
        to(previous)
    arr = np.asarray(times) if times else np.zeros(1)
    return {"latency_mean_ms": float(arr.mean()), "latency_p95_ms": float(np.percentile(arr, 95))}
