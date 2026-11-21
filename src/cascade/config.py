"""Typed configuration loaded from YAML (+ optional overrides).

A config file may be a full config (``default.yaml``) or a partial override file
(e.g. ``low_resource.yaml``). Partial files are deep-merged on top of ``default.yaml``
found in the same directory. CLI overrides use dotted keys: ``llm.top_k=3``.
"""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

DEFAULT_CONFIG_NAME = "default.yaml"


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PathsConfig(_Strict):
    data_dir: Path = Path("data")
    artifacts_dir: Path = Path("artifacts")
    results_dir: Path = Path("results")
    label_descriptions: Path = Path("data/label_descriptions.yaml")


class DataConfig(_Strict):
    train_frac: float = Field(0.60, gt=0, lt=1)
    calib_frac: float = Field(0.15, gt=0, lt=1)
    initial_train_frac: float = Field(1.0, gt=0, le=1)
    rounds: int = Field(4, ge=1)

    @model_validator(mode="after")
    def _check_fracs(self) -> DataConfig:
        if self.train_frac + self.calib_frac >= 1.0:
            raise ValueError("train_frac + calib_frac must be < 1 (stream gets the remainder)")
        return self


class S1Config(_Strict):
    # Name of the transformer S1 (also its artifacts folder prefix); "tfidf" = baseline A.
    model: Literal["distilbert", "roberta", "deberta", "tfidf"] = "distilbert"
    pretrained: str = "distilbert/distilbert-base-uncased"
    max_length: int = 64
    epochs: int = 5
    lr: float = 5.0e-5
    batch_size: int = 32
    weight_decay: float = 0.01
    warmup_ratio: float = 0.1
    dev_frac_of_train: float = Field(0.10, gt=0, lt=1)
    device: Literal["auto", "cuda", "mps", "cpu"] = "auto"
    patience: int = Field(2, ge=1)
    eval_batch_size: int = 128
    amp: bool = True
    latency_samples: int = 200


class TfidfConfig(_Strict):
    ngram_max: int = Field(2, ge=1)
    min_df: int = Field(1, ge=1)
    C: float = Field(10.0, gt=0)
    max_iter: int = 2000


class CalibrationConfig(_Strict):
    method: Literal["temperature", "none"] = "temperature"
    ece_bins: int = 15


class RoutingConfig(_Strict):
    mode: Literal["target_escalation", "target_accuracy"] = "target_escalation"
    target_escalation_rate: float = Field(0.25, ge=0, le=1)
    target_selective_accuracy: float = Field(0.97, ge=0, le=1)
    min_margin: float = Field(0.0, ge=0, le=1)


class LLMConfig(_Strict):
    provider: Literal["ollama", "openai_compat"] = "ollama"
    base_url: str = "http://localhost:11434"
    model: str = "qwen2.5:7b-instruct"
    api_key_env: str = "LLM_API_KEY"
    prompt_version: str = "v1"
    mode: Literal["candidates", "full"] = "candidates"
    top_k: int = Field(5, ge=1, le=77)
    shuffle_candidates: bool = True
    few_shot_examples_per_label: int = Field(2, ge=0)
    n_samples: int = Field(1, ge=1)
    min_agreement: int = Field(2, ge=1)
    trust_rule: Literal["self_confidence", "agreement", "fusion"] = "self_confidence"
    fusion_weight: float = Field(0.5, ge=0)  # D-018: bonus for the LLM's label in the fusion rule
    fusion_min_score: float | None = None  # fusion: defer below this score (None = never)
    temperature: float = 0.0
    sc_temperature: float = 0.7
    max_tokens: int = 150
    timeout_s: float = 30
    network_retries: int = Field(1, ge=0)
    concurrency: int = Field(1, ge=1, le=16)
    num_ctx: int = Field(2048, ge=512)
    keep_alive: str = "30m"
    think: bool | None = None  # Ollama "think" flag for thinking models; None = not sent
    price_per_1k_input: float = 0.00015
    price_per_1k_output: float = 0.0006


class LoopConfig(_Strict):
    label_source: Literal["llm", "gold"] = "llm"
    min_margin_sel: float = 0.20
    per_class_cap: int = 30
    retrain_from: Literal["pretrained", "previous"] = "pretrained"


class EvalConfig(_Strict):
    n_seeds: int = 1
    tau_grid_points: int = 101
    run_llm_only: bool = True
    llm_only_max_items: int | None = None
    run_llm_only_full: bool = True  # baseline B (77 labels); False keeps B from an earlier run
    fusion_variants: bool = True  # run-static also reports E'' (fusion) and E''' (fusion+budget)
    fusion_budget_min_score: float | None = None  # E''': fusion_min_score chosen on Calibration


class FinetuneConfig(_Strict):
    """Data export for fine-tuning the System 2 LLM (D-016)."""

    none_rate: float = Field(0.10, ge=0, lt=1)  # share of records whose target is none_of_these
    negatives_model: str = "distilbert"  # S1 whose logits pick the hard negative candidates
    output_dir: Path = Path("artifacts/finetune")


class Config(_Strict):
    """Root configuration object."""

    seed: int = 42
    run_name: str = "default"
    paths: PathsConfig = PathsConfig()
    data: DataConfig = DataConfig()
    s1: S1Config = S1Config()
    tfidf: TfidfConfig = TfidfConfig()
    calibration: CalibrationConfig = CalibrationConfig()
    routing: RoutingConfig = RoutingConfig()
    llm: LLMConfig = LLMConfig()
    loop: LoopConfig = LoopConfig()
    eval: EvalConfig = EvalConfig()
    finetune: FinetuneConfig = FinetuneConfig()

    def to_dict(self) -> dict[str, Any]:
        """Return a plain, YAML-serialisable dict."""
        return self.model_dump(mode="json")


def deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    """Recursively merge ``override`` into a copy of ``base``."""
    out = copy.deepcopy(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = deep_merge(out[key], value)
        else:
            out[key] = copy.deepcopy(value)
    return out


def parse_overrides(overrides: list[str] | None) -> dict[str, Any]:
    """Turn ``["llm.top_k=3", "seed=1"]`` into a nested dict (values parsed as YAML)."""
    result: dict[str, Any] = {}
    for item in overrides or []:
        if "=" not in item:
            raise ValueError(f"Override must look like key.sub=value, got {item!r}")
        key, raw = item.split("=", 1)
        node = result
        parts = key.strip().split(".")
        for part in parts[:-1]:
            node = node.setdefault(part, {})
        node[parts[-1]] = yaml.safe_load(raw)
    return result


def _read_yaml(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def load_config(path: str | Path, overrides: list[str] | None = None) -> Config:
    """Load a config file, merging it on top of ``default.yaml`` when it is partial."""
    path = Path(path)
    raw = _read_yaml(path)
    default_path = path.parent / DEFAULT_CONFIG_NAME
    if path.name != DEFAULT_CONFIG_NAME and default_path.exists():
        raw = deep_merge(_read_yaml(default_path), raw)
    raw = deep_merge(raw, parse_overrides(overrides))
    return Config.model_validate(raw)
