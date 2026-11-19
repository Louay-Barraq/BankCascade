"""Load BANKING77 from Hugging Face (with fallbacks) and cache it as parquet in ``data/raw``."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pandas as pd

from cascade.utils import get_logger

N_TRAIN = 10_003
N_TEST = 3_080
N_LABELS = 77

log = get_logger(__name__)


def _from_hf(dataset: Any) -> tuple[pd.DataFrame, pd.DataFrame, list[str]]:
    """Convert a HF DatasetDict with ``text`` + ``label`` (+ optional ``label_text``)."""
    train = dataset["train"].to_pandas()
    test = dataset["test"].to_pandas()
    feature = dataset["train"].features["label"]
    names: list[str] | None = getattr(feature, "names", None)

    if names is None:
        # Mirror without ClassLabel metadata: rebuild names from label_text.
        if "label_text" not in train.columns:
            raise ValueError("Dataset has neither ClassLabel names nor a label_text column")
        both = pd.concat([train, test])
        if pd.api.types.is_integer_dtype(both["label"]):
            pairs = both.drop_duplicates("label").sort_values("label")
            names = pairs["label_text"].tolist()
        else:
            names = sorted(both["label_text"].unique())
            mapping = {n: i for i, n in enumerate(names)}
            train["label"] = train["label_text"].map(mapping)
            test["label"] = test["label_text"].map(mapping)
    return train[["text", "label"]], test[["text", "label"]], list(names)


def _attempts() -> list[tuple[str, Callable[[], Any]]]:
    from datasets import load_dataset

    return [
        ("PolyAI/banking77", lambda: load_dataset("PolyAI/banking77")),
        (
            "PolyAI/banking77@refs/convert/parquet",
            lambda: load_dataset("PolyAI/banking77", revision="refs/convert/parquet"),
        ),
        ("mteb/banking77", lambda: load_dataset("mteb/banking77")),
    ]


def _finalise(
    train: pd.DataFrame, test: pd.DataFrame, names: list[str]
) -> tuple[pd.DataFrame, pd.DataFrame, list[str]]:
    train = train.reset_index(drop=True).copy()
    test = test.reset_index(drop=True).copy()
    train["label"] = train["label"].astype(int)
    test["label"] = test["label"].astype(int)
    train.insert(0, "id", [f"train_{i:05d}" for i in range(1, len(train) + 1)])
    test.insert(0, "id", [f"test_{i:05d}" for i in range(1, len(test) + 1)])
    assert len(train) == N_TRAIN, f"expected {N_TRAIN} train rows, got {len(train)}"
    assert len(test) == N_TEST, f"expected {N_TEST} test rows, got {len(test)}"
    assert len(names) == N_LABELS, f"expected {N_LABELS} labels, got {len(names)}"
    assert train["label"].between(0, N_LABELS - 1).all()
    assert test["label"].between(0, N_LABELS - 1).all()
    return train, test, names


def load_banking77(
    raw_dir: str | Path | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame, list[str]]:
    """Return ``(train_df, test_df, label_names)`` with columns ``id, text, label``.

    If ``raw_dir`` holds a cached copy it is used; otherwise the dataset is downloaded
    (trying the sources in TECHNICAL_SPEC §4.1 in order) and cached there.
    """
    raw = Path(raw_dir) if raw_dir is not None else None
    if raw is not None and (raw / "labels.json").exists():
        train = pd.read_parquet(raw / "train.parquet")
        test = pd.read_parquet(raw / "test.parquet")
        names = json.loads((raw / "labels.json").read_text(encoding="utf-8"))
        assert len(train) == N_TRAIN and len(test) == N_TEST and len(names) == N_LABELS
        return train, test, names

    errors: list[str] = []
    for source, attempt in _attempts():
        try:
            train, test, names = _from_hf(attempt())
            log.info("Loaded BANKING77 from %s", source)
            break
        except Exception as exc:  # noqa: BLE001 - try the next source
            log.warning("Could not load %s: %s", source, exc)
            errors.append(f"{source}: {exc}")
    else:
        raise RuntimeError("All BANKING77 sources failed:\n" + "\n".join(errors))

    train, test, names = _finalise(train, test, names)
    if raw is not None:
        raw.mkdir(parents=True, exist_ok=True)
        train.to_parquet(raw / "train.parquet", index=False)
        test.to_parquet(raw / "test.parquet", index=False)
        (raw / "labels.json").write_text(json.dumps(names, indent=1), encoding="utf-8")
        log.info("Cached raw dataset in %s", raw)
    return train, test, names
