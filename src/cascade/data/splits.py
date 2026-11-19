"""Train / Calibration / Stream / Test splits with ID-based leakage checks (FR-D2..D5)."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split

from cascade.config import Config, DataConfig
from cascade.utils import get_logger

log = get_logger(__name__)
SPLIT_NAMES = ("train", "calib", "stream", "test")


class LeakageError(AssertionError):
    """Raised when two splits share item IDs."""


@dataclass
class Splits:
    """The four evaluation splits. ``stream`` has an extra ``chunk`` column (1..rounds)."""

    train: pd.DataFrame
    calib: pd.DataFrame
    stream: pd.DataFrame
    test: pd.DataFrame

    def as_dict(self) -> dict[str, pd.DataFrame]:
        return {name: getattr(self, name) for name in SPLIT_NAMES}

    def stream_chunk(self, r: int) -> pd.DataFrame:
        """Stream items of round ``r`` (1-based)."""
        return self.stream[self.stream["chunk"] == r].reset_index(drop=True)


def assert_disjoint(*id_groups: Iterable[str], names: Iterable[str] | None = None) -> None:
    """Raise ``LeakageError`` if any two groups of IDs overlap (or a group has duplicates)."""
    groups = [list(g) for g in id_groups]
    labels = list(names) if names is not None else [f"group{i}" for i in range(len(groups))]
    sets = []
    for label, g in zip(labels, groups, strict=True):
        s = set(g)
        if len(s) != len(g):
            raise LeakageError(f"duplicate IDs inside {label}")
        sets.append(s)
    for i in range(len(sets)):
        for j in range(i + 1, len(sets)):
            overlap = sets[i] & sets[j]
            if overlap:
                example = sorted(overlap)[:3]
                raise LeakageError(
                    f"{labels[i]} and {labels[j]} share {len(overlap)} IDs, e.g. {example}"
                )


def assert_splits_disjoint(splits: Splits) -> None:
    """Check all four splits are pairwise disjoint (call before every training run)."""
    d = splits.as_dict()
    assert_disjoint(*(df["id"] for df in d.values()), names=d.keys())


def make_splits(
    train_df: pd.DataFrame, test_df: pd.DataFrame, data_cfg: DataConfig, seed: int
) -> Splits:
    """Stratified split of the official train set into Train / Calibration / Stream.

    With ``initial_train_frac < 1`` only that (stratified) fraction of Train is kept;
    the rest is dropped (not moved to Stream) so Calibration/Stream stay comparable.
    """
    train, rest = train_test_split(
        train_df, train_size=data_cfg.train_frac, stratify=train_df["label"], random_state=seed
    )
    calib_share = data_cfg.calib_frac / (1.0 - data_cfg.train_frac)
    calib, stream = train_test_split(
        rest, train_size=calib_share, stratify=rest["label"], random_state=seed
    )
    if data_cfg.initial_train_frac < 1.0:
        train, _ = train_test_split(
            train,
            train_size=data_cfg.initial_train_frac,
            stratify=train["label"],
            random_state=seed,
        )

    stream = stream.sample(frac=1.0, random_state=seed).reset_index(drop=True)
    chunks = np.array_split(np.arange(len(stream)), data_cfg.rounds)
    stream["chunk"] = 0
    for r, idx in enumerate(chunks, start=1):
        stream.loc[idx, "chunk"] = r

    splits = Splits(
        train=train.sort_values("id").reset_index(drop=True),
        calib=calib.sort_values("id").reset_index(drop=True),
        stream=stream,
        test=test_df.reset_index(drop=True).copy(),
    )
    assert_splits_disjoint(splits)
    return splits


def make_dev_split(
    train: pd.DataFrame, dev_frac: float, seed: int
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Carve the early-stopping dev slice out of Train (never out of Calibration)."""
    # Stratify only if every class has >= 2 items (low-resource safety).
    counts = train["label"].value_counts()
    stratify = train["label"] if counts.min() >= 2 else None
    fit, dev = train_test_split(train, test_size=dev_frac, stratify=stratify, random_state=seed)
    return fit.reset_index(drop=True), dev.reset_index(drop=True)


def splits_dir(cfg: Config) -> Path:
    """Folder for the splits of this config (different data settings never overwrite)."""
    d = cfg.data
    name = f"seed{cfg.seed}_tr{d.train_frac}_ca{d.calib_frac}_itf{d.initial_train_frac}_r{d.rounds}"
    return Path(cfg.paths.data_dir) / "splits" / name


def class_distribution(splits: Splits, label_names: list[str]) -> pd.DataFrame:
    """Per-label counts for every split."""
    table = pd.DataFrame({"label": range(len(label_names)), "name": label_names})
    for name, df in splits.as_dict().items():
        table[name] = table["label"].map(df["label"].value_counts()).fillna(0).astype(int)
    return table


def save_splits(splits: Splits, out_dir: Path, label_names: list[str]) -> None:
    """Write each split to parquet plus a class-distribution CSV."""
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, df in splits.as_dict().items():
        df.to_parquet(out_dir / f"{name}.parquet", index=False)
    dist = class_distribution(splits, label_names)
    dist.to_csv(out_dir / "class_distribution.csv", index=False)
    sizes = {name: len(df) for name, df in splits.as_dict().items()}
    log.info("Saved splits to %s: %s", out_dir, sizes)
    log.info(
        "Min/max items per class — train %d/%d, calib %d/%d",
        dist["train"].min(),
        dist["train"].max(),
        dist["calib"].min(),
        dist["calib"].max(),
    )


def load_splits(in_dir: Path) -> Splits:
    """Load splits saved by ``save_splits`` and re-check disjointness."""
    if not (in_dir / "train.parquet").exists():
        raise FileNotFoundError(f"No splits in {in_dir}; run `cascade.cli prepare-data` first.")
    splits = Splits(**{name: pd.read_parquet(in_dir / f"{name}.parquet") for name in SPLIT_NAMES})
    assert_splits_disjoint(splits)
    return splits
