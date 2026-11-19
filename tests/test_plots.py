"""Charts render from run-folder CSVs without errors."""

import json

import numpy as np
import pandas as pd

from cascade.eval.plots import plot_rounds, plot_static
from cascade.routing.thresholds import sweep_thresholds
from cascade.uncertainty.calibration import reliability_bins


def test_static_and_round_charts(tmp_path) -> None:
    rng = np.random.default_rng(0)
    conf = rng.uniform(size=300)
    correct = rng.uniform(size=300) < conf
    sweep = pd.concat(
        [
            sweep_thresholds(conf, correct, 21).add_suffix("_calibrated"),
            sweep_thresholds(conf**0.5, correct, 21).add_suffix("_raw"),
        ],
        axis=1,
    )
    sweep.to_csv(tmp_path / "threshold_sweep.csv", index=False)
    probs = rng.dirichlet(np.ones(5), size=300)
    labels = rng.integers(0, 5, 300)
    for name in ("reliability_before", "reliability_after"):
        reliability_bins(probs, labels, 10).to_csv(tmp_path / f"{name}.csv", index=False)
    pd.DataFrame(
        {
            "accuracy_deferred_wrong": [0.9, 0.92],
            "cost_per_1k_usd": [0, 0.1],
            "latency_mean_ms": [10, 300],
        },
        index=["A' DistilBERT", "E Calibrated cascade"],
    ).rename_axis("system").to_csv(tmp_path / "main_table.csv")
    (tmp_path / "metrics.json").write_text(json.dumps({"calibration": {"tau": 0.6}}))
    plot_static(tmp_path)
    assert len(list((tmp_path / "plots").glob("*.png"))) == 4

    rounds = pd.DataFrame(
        {
            "round": [0, 1, 2],
            "s1_coverage": [0.7, 0.75, 0.8],
            "deferral_rate": [0.03] * 3,
            "escalation_rate": [0.3, 0.25, 0.2],
            "s1_accuracy": [0.9, 0.91, 0.92],
            "s1_macro_f1": [0.89, 0.9, 0.91],
            "s1_coverage_at_target_acc": [0.5, 0.55, 0.6],
        }
    )
    rdir = tmp_path / "x_run-rounds-llm"
    (rdir / "plots").mkdir(parents=True)
    rounds.to_csv(rdir / "rounds.csv", index=False)
    plot_rounds(rdir, {"gold": rdir})
    assert (rdir / "plots" / "6_learning_progression.png").exists()
