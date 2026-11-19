"""Label names, readable descriptions and few-shot examples (taken from Train only)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd
import yaml


@dataclass(frozen=True)
class LabelInfo:
    """Everything the prompt builder needs to know about the 77 labels."""

    names: list[str]
    descriptions: list[str]
    examples: list[list[str]]

    @property
    def label2id(self) -> dict[str, int]:
        return {n: i for i, n in enumerate(self.names)}

    def __len__(self) -> int:
        return len(self.names)


def auto_description(name: str) -> str:
    """Readable label: ``Refund_not_showing_up`` → ``refund not showing up``."""
    return name.replace("_", " ").strip().lower()


def load_descriptions(path: Path | None, names: list[str]) -> list[str]:
    """Hand-written descriptions from YAML (``label: text``) where given, else automatic."""
    custom: dict[str, str] = {}
    if path is not None and Path(path).exists():
        custom = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
        unknown = set(custom) - set(names)
        if unknown:
            raise ValueError(f"Unknown labels in {path}: {sorted(unknown)}")
    return [custom.get(n, auto_description(n)) for n in names]


def pick_examples(train: pd.DataFrame, n_labels: int, k: int, seed: int) -> list[list[str]]:
    """``k`` example utterances per label, sampled from Train with a fixed seed."""
    out: list[list[str]] = []
    for label in range(n_labels):
        texts = train.loc[train["label"] == label, "text"]
        n = min(k, len(texts))
        out.append(texts.sample(n=n, random_state=seed).tolist() if n else [])
    return out


def build_label_info(
    names: list[str],
    train: pd.DataFrame,
    examples_per_label: int,
    seed: int,
    descriptions_path: Path | None = None,
) -> LabelInfo:
    """Build ``LabelInfo``. ``train`` must be the Train split (never Calibration/Test)."""
    return LabelInfo(
        names=list(names),
        descriptions=load_descriptions(descriptions_path, list(names)),
        examples=pick_examples(train, len(names), examples_per_label, seed),
    )
