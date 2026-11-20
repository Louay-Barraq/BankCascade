"""Shared loading helpers used by CLI commands (splits, labels, S1 model, cached logits)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from cascade.config import Config
from cascade.data.labels import LabelInfo, build_label_info
from cascade.data.load import load_banking77
from cascade.data.splits import Splits, load_splits, splits_dir
from cascade.models.base import Classifier
from cascade.models.factory import load_model, model_dir


def raw_dir(cfg: Config) -> Path:
    return Path(cfg.paths.data_dir) / "raw"


def label_names(cfg: Config) -> list[str]:
    return load_banking77(raw_dir(cfg))[2]


def get_splits(cfg: Config) -> Splits:
    return load_splits(splits_dir(cfg))


def get_label_info(cfg: Config, splits: Splits) -> LabelInfo:
    """Label descriptions + few-shot examples drawn from Train only."""
    return build_label_info(
        label_names(cfg),
        splits.train,
        cfg.llm.few_shot_examples_per_label,
        cfg.seed,
        cfg.paths.label_descriptions,
    )


def s1_model_dir(cfg: Config, model_name: str | None = None, round_: int = 0) -> Path:
    name = model_name or cfg.s1.model
    return model_dir(cfg, name, f"{splits_dir(cfg).name}_r{round_}")


def get_s1(cfg: Config, model_name: str | None = None, round_: int = 0) -> Classifier:
    path = s1_model_dir(cfg, model_name, round_)
    if not path.exists():
        raise FileNotFoundError(f"No trained S1 at {path}; run `cascade.cli train-s1` first.")
    return load_model(path, model_name or cfg.s1.model)


def save_logits(path: Path, split: str, ids: pd.Series, logits: np.ndarray) -> None:
    np.savez_compressed(path / f"logits_{split}.npz", ids=np.asarray(ids, dtype=str), logits=logits)


def get_logits(
    cfg: Config, df: pd.DataFrame, split: str, model_name: str | None = None, round_: int = 0
) -> np.ndarray:
    """S1 logits for ``df`` — from the cache next to the model if IDs match, else computed."""
    path = s1_model_dir(cfg, model_name, round_) / f"logits_{split}.npz"
    if path.exists():
        data = np.load(path, allow_pickle=False)
        if list(data["ids"]) == list(df["id"]):
            return data["logits"]
    return get_s1(cfg, model_name, round_).predict_logits(df["text"].tolist())


def build_cascade(cfg: Config, use_llm: bool = True):  # noqa: ANN201 - avoid import cycle
    """Ready-to-use cascade for single messages (CLI ``predict`` and the Streamlit app).

    Loads the round-0 S1 model and its saved calibration (``calibrate`` / ``run-static``).
    With ``use_llm=False`` escalated items go straight to the human queue.
    Returns ``(cascade, label_info, calibration)``.
    """
    from cascade.llm.client import make_client
    from cascade.llm.system2 import System2
    from cascade.pipeline.calibrate import CalibrationResult
    from cascade.pipeline.cascade import Cascade
    from cascade.routing.router import Router

    splits = get_splits(cfg)
    labels = get_label_info(cfg, splits)
    cal = CalibrationResult.load(s1_model_dir(cfg))
    s2 = None
    if use_llm:
        s2 = System2(
            cfg.llm,
            make_client(cfg.llm),
            labels,
            Path(cfg.paths.artifacts_dir) / "llm_cache",
            cfg.seed,
        )
    casc = Cascade(
        get_s1(cfg),
        cal.temperature,
        Router(cal.tau, cfg.routing.min_margin),
        s2,
        cfg.llm.top_k,
        concurrency=cfg.llm.concurrency,
    )
    return casc, labels, cal
