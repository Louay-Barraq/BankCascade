"""Tests for shared utilities."""

import random
from pathlib import Path

import numpy as np
import yaml

from cascade.config import load_config
from cascade.utils import Timer, create_run_dir, set_seed, sha256_text

CONFIG_DIR = Path(__file__).resolve().parents[1] / "config"


def test_set_seed_reproducible() -> None:
    set_seed(1)
    a = (random.random(), np.random.rand())
    set_seed(1)
    assert (random.random(), np.random.rand()) == a


def test_sha256_text_is_separator_safe() -> None:
    assert sha256_text("ab", "c") != sha256_text("a", "bc")
    assert sha256_text("x") == sha256_text("x")


def test_create_run_dir(tmp_path: Path) -> None:
    cfg = load_config(CONFIG_DIR / "default.yaml", [f"paths.results_dir={tmp_path}"])
    run_dir = create_run_dir(cfg, "test-cmd")
    assert (run_dir / "plots").is_dir()
    assert (run_dir / "git_hash.txt").read_text().strip()
    saved = yaml.safe_load((run_dir / "config.yaml").read_text())
    assert saved["seed"] == cfg.seed
    assert create_run_dir(cfg, "test-cmd") != run_dir  # same-second runs don't collide


def test_timer_accumulates() -> None:
    t = Timer()
    with t:
        pass
    with t:
        pass
    assert t.elapsed_ms >= 0


def test_logits_cache_roundtrip(tmp_path: Path) -> None:
    import pandas as pd

    from cascade.pipeline.context import save_logits

    ids = pd.Series(["a", "b"], dtype="string")
    save_logits(tmp_path, "calib", ids, np.zeros((2, 3)))
    data = np.load(tmp_path / "logits_calib.npz", allow_pickle=False)
    assert list(data["ids"]) == ["a", "b"]
