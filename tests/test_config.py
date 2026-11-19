"""Tests for config loading and overrides."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from cascade.config import deep_merge, load_config, parse_overrides

CONFIG_DIR = Path(__file__).resolve().parents[1] / "config"


def test_default_config_loads() -> None:
    cfg = load_config(CONFIG_DIR / "default.yaml")
    assert cfg.seed == 42
    assert cfg.data.initial_train_frac == 1.0
    assert cfg.llm.top_k == 5


def test_partial_config_merges_on_default() -> None:
    cfg = load_config(CONFIG_DIR / "low_resource.yaml")
    assert cfg.run_name == "low_resource"
    assert cfg.data.initial_train_frac == 0.30
    assert cfg.data.train_frac == 0.60  # inherited from default.yaml


def test_cli_overrides() -> None:
    cfg = load_config(CONFIG_DIR / "default.yaml", ["llm.top_k=3", "loop.label_source=gold"])
    assert cfg.llm.top_k == 3
    assert cfg.loop.label_source == "gold"


def test_unknown_key_rejected() -> None:
    with pytest.raises(ValidationError):
        load_config(CONFIG_DIR / "default.yaml", ["llm.not_a_key=1"])


def test_invalid_fractions_rejected() -> None:
    with pytest.raises(ValidationError):
        load_config(CONFIG_DIR / "default.yaml", ["data.train_frac=0.9", "data.calib_frac=0.2"])


def test_parse_overrides_and_merge() -> None:
    assert parse_overrides(["a.b=1", "c=x"]) == {"a": {"b": 1}, "c": "x"}
    assert deep_merge({"a": {"b": 1, "c": 2}}, {"a": {"b": 3}}) == {"a": {"b": 3, "c": 2}}
    with pytest.raises(ValueError):
        parse_overrides(["no_equals_sign"])
