"""Fit temperature + τ on Calibration and persist them next to the S1 model (T2.2, T2.3)."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from cascade.config import Config
from cascade.routing.thresholds import pick_tau, sweep_thresholds
from cascade.uncertainty.calibration import TemperatureScaler, ece, reliability_bins
from cascade.uncertainty.features import compute_features

CALIBRATION_FILE = "calibration.json"


@dataclass
class CalibrationResult:
    """Temperature, thresholds and calibration quality measured on Calibration."""

    temperature: float
    tau: float  # calibrated confidence threshold (system E)
    tau_raw: float  # uncalibrated threshold for the same routing target (system D)
    ece_before: float
    ece_after: float
    calib_escalation_rate: float
    calib_selective_accuracy: float

    def save(self, model_dir: Path) -> None:
        (model_dir / CALIBRATION_FILE).write_text(json.dumps(asdict(self), indent=2))

    @classmethod
    def load(cls, model_dir: Path) -> CalibrationResult:
        path = model_dir / CALIBRATION_FILE
        if not path.exists():
            raise FileNotFoundError(f"{path} missing; run `cascade.cli calibrate` first.")
        return cls(**json.loads(path.read_text()))


def fit_calibration(
    cfg: Config, logits: np.ndarray, labels: np.ndarray
) -> tuple[CalibrationResult, dict[str, pd.DataFrame]]:
    """Fit on **Calibration** logits/labels only. Returns the result + tables to save."""
    labels = np.asarray(labels)
    raw = compute_features(logits, 1.0, cfg.llm.top_k)
    if cfg.calibration.method == "temperature":
        temperature = TemperatureScaler().fit(logits, labels).temperature
    else:
        temperature = 1.0
    cal = compute_features(logits, temperature, cfg.llm.top_k)
    correct = cal.pred == labels  # argmax is unchanged by T

    tau = pick_tau(cal.max_prob, correct, cfg.routing)
    tau_raw = pick_tau(raw.max_prob, correct, cfg.routing)
    accepted = (cal.max_prob >= tau) & (cal.margin >= cfg.routing.min_margin)
    bins = cfg.calibration.ece_bins
    result = CalibrationResult(
        temperature=float(temperature),
        tau=float(tau),
        tau_raw=float(tau_raw),
        ece_before=ece(raw.probs, labels, bins),
        ece_after=ece(cal.probs, labels, bins),
        calib_escalation_rate=float(1 - accepted.mean()),
        calib_selective_accuracy=float(correct[accepted].mean()) if accepted.any() else np.nan,
    )
    tables = {
        "reliability_before_calib": reliability_bins(raw.probs, labels, bins),
        "reliability_after_calib": reliability_bins(cal.probs, labels, bins),
        "threshold_sweep_calib": sweep_thresholds(cal.max_prob, correct, cfg.eval.tau_grid_points),
    }
    return result, tables
