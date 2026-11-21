"""Web export helpers: JSON cleaning, probe table, Laboratoire arrays."""

import json
import math

import numpy as np
import pandas as pd

from cascade.web.export import _clean, _lab_items, _probes


def test_clean_makes_json_safe() -> None:
    out = _clean({"a": np.float64(0.5), "b": float("nan"), "c": [np.int64(3), math.inf], 4: "x"})
    assert out == {"a": 0.5, "b": None, "c": [3, None], "4": "x"}
    json.dumps(out)  # serialisable


def test_probes_keeps_only_escalated_set_runs(tmp_path) -> None:
    good = tmp_path / "20261121-000000_x_llm-probe"
    good.mkdir()
    (good / "metrics.json").write_text(
        json.dumps(
            {
                "n": 375,
                "llm_model": "m",
                "cand_accuracy": 0.6,
                "cascade_estimate": {"fusion": {"coverage": 1.0}},
            }
        )
    )
    (good / "config.yaml").write_text("llm:\n  prompt_version: v2\n")
    old = tmp_path / "20261120-000000_y_llm-probe"
    old.mkdir()
    (old / "metrics.json").write_text(json.dumps({"n": 200, "cand_accuracy": 0.47}))
    rows = _probes(tmp_path)
    assert len(rows) == 1 and rows[0]["prompt"] == "v2" and rows[0]["fusion"] == {"coverage": 1.0}


def test_lab_items_shapes() -> None:
    frame = pd.DataFrame(
        {
            "gold": [1, 2],
            "s1_topk": [np.array([1, 3]), np.array([4, 2])],
            "s1_topk_probs": [np.array([0.9, 0.1]), np.array([0.6, 0.3])],
            "llm_label": pd.array([1, pd.NA], dtype="Int64"),
            "llm_trusted": [True, False],
            "llm_latency_ms": [1200.4, 0.0],
        }
    )
    lab = _lab_items(frame)
    assert lab["llm"] == [1, None] and lab["s1_topk"] == [[1, 3], [4, 2]]
    assert lab["llm_trusted"] == [True, False] and len(lab["s1_probs"][0]) == 2
