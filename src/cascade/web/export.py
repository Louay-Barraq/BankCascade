"""Export experiment results as small JSON files for the web app (`app/web/data/`).

The app only *reads* these files (thin by design, like the Streamlit demo): it never trains or
tunes anything. The Laboratoire page replays the cascade on the B′ Test subsample, where every
message has an LLM answer — an illustration of the trade-offs, clearly labelled as such; all
decisions of the study were made on Calibration (golden rule 2).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from cascade.config import Config
from cascade.pipeline.context import label_names
from cascade.utils import get_logger

log = get_logger(__name__)

WEB_DATA_DIR = Path("app/web/data")


def _latest(results_dir: Path, kind: str) -> Path | None:
    """Newest finished run of ``kind`` ("run-static", "run-rounds" also matches "run-rounds-llm")."""
    runs = sorted(p for p in results_dir.glob(f"*_{kind}*") if (p / "metrics.json").exists())
    return runs[-1] if runs else None


def _clean(obj: Any) -> Any:
    """JSON-safe: NaN → None, numpy → Python."""
    if isinstance(obj, dict):
        return {str(k): _clean(v) for k, v in obj.items()}
    if isinstance(obj, list | tuple):
        return [_clean(v) for v in obj]
    if isinstance(obj, np.generic):
        obj = obj.item()
    if isinstance(obj, float) and not np.isfinite(obj):
        return None
    return obj


def _write(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(_clean(data), ensure_ascii=False, separators=(",", ":")), "utf-8")


def _probes(results_dir: Path) -> list[dict]:
    """One row per escalated-set probe (n = 375) — the System 2 comparison."""
    rows = []
    for p in sorted(results_dir.glob("*_llm-probe*")):
        f = p / "metrics.json"
        if not f.exists():
            continue
        m = json.loads(f.read_text(encoding="utf-8"))
        if m.get("n") != 375 or "cand_accuracy" not in m:
            continue
        cfg = (
            (p / "config.yaml").read_text(encoding="utf-8") if (p / "config.yaml").exists() else ""
        )
        prompt = next(
            (ln.split(":")[1].strip() for ln in cfg.splitlines() if "prompt_version:" in ln), ""
        )
        est = m.get("cascade_estimate", {})
        rows.append(
            {
                "run": p.name,
                "model": m.get("llm_model"),
                "prompt": prompt,
                "llm_accuracy": m["cand_accuracy"],
                "none_rate": m.get("cand_none_rate"),
                "latency_ms": m.get("cand_latency_mean_ms"),
                "s1_accuracy": m.get("s1_accuracy"),
                "self_confidence": est.get("self_confidence"),
                "agreement": est.get("agreement"),
                "fusion": est.get("fusion"),
            }
        )
    return rows


def _lab_items(frame: pd.DataFrame) -> dict[str, list]:
    """Compact per-message arrays for the Laboratoire page (B′ frame: LLM answer for all)."""
    return {
        "gold": frame["gold"].astype(int).tolist(),
        "s1_topk": [list(map(int, t)) for t in frame["s1_topk"]],
        "s1_probs": [[round(float(x), 5) for x in t] for t in frame["s1_topk_probs"]],
        "llm": [None if pd.isna(x) else int(x) for x in frame["llm_label"]],
        "llm_trusted": frame["llm_trusted"].astype(bool).tolist(),
        "llm_latency_ms": frame["llm_latency_ms"].round(0).tolist(),
    }


def _examples(frames: dict[str, pd.DataFrame], names: list[str], k: int = 3) -> list[dict]:
    """Illustrative Test messages for the journey page: S1 easy, LLM rescue/mistake, deferral."""
    e = frames.get("E")
    if e is None:
        return []
    llm_right = e["label"].astype("float") == e["gold"]
    s1_right = e["s1_label"] == e["gold"]
    groups = {
        "s1": e[(e["route"] == "s1") & s1_right],
        "rescue": e[(e["route"] == "llm") & llm_right & ~s1_right],
        "llm_wrong": e[(e["route"] == "llm") & ~llm_right],
        "human": e[e["route"] == "human"],
    }
    out = []
    for kind, g in groups.items():
        g = g[g["text"].str.len().between(20, 110)]
        for _, r in g.sample(n=min(k, len(g)), random_state=7).iterrows():
            out.append(
                {
                    "kind": kind,
                    "id": r["id"],
                    "text": r["text"],
                    "gold": names[int(r["gold"])],
                    "trace": {
                        "s1_topk": [names[int(i)] for i in r["s1_topk"]],
                        "s1_probs": [float(x) for x in r["s1_topk_probs"]],
                        "s1_conf": float(r["s1_conf"]),
                        "route": r["route"],
                        "llm_label": None
                        if pd.isna(r["llm_label"])
                        else names[int(r["llm_label"])],
                        "llm_candidates": [names[int(i)] for i in r["llm_candidates"]]
                        if isinstance(r["llm_candidates"], list | np.ndarray)
                        and len(r["llm_candidates"])
                        else [],
                        "llm_rationale": r["llm_rationale"]
                        if isinstance(r["llm_rationale"], str)
                        else None,
                        "llm_trusted": None
                        if pd.isna(r["llm_trusted"])
                        else bool(r["llm_trusted"]),
                        "defer_reason": r["defer_reason"]
                        if isinstance(r["defer_reason"], str)
                        else None,
                        "label": None if pd.isna(r["label"]) else names[int(r["label"])],
                    },
                }
            )
    return out


def export_web_data(
    cfg: Config, static_run: Path | None = None, out_dir: Path = WEB_DATA_DIR
) -> Path:
    """Write meta.json, results.json, lab.json and examples.json; returns ``out_dir``."""
    results_dir = Path("results")
    static_run = static_run or _latest(results_dir, "run-static")
    if static_run is None:
        raise FileNotFoundError("No run-static results found in results/")
    names = label_names(cfg)
    metrics = json.loads((static_run / "metrics.json").read_text(encoding="utf-8"))
    table = pd.read_csv(static_run / "main_table.csv")
    if not table["system"].str.startswith("B LLM-only").any():  # B kept from an earlier run (D-018)
        for older in sorted(results_dir.glob("*_run-static"), reverse=True):
            t = older / "main_table.csv"
            if older != static_run and t.exists():
                prev = pd.read_csv(t)
                b = prev[prev["system"] == "B LLM-only (full labels)"].copy()
                if len(b):
                    b["system"] = f"B LLM-only (full labels) [run {older.name[:15]}]"
                    table = pd.concat([table, b], ignore_index=True)
                    break
    sweep = pd.read_csv(static_run / "threshold_sweep.csv")
    frames = {
        p.stem.replace("predictions_test_", ""): pd.read_parquet(p)
        for p in static_run.glob("predictions_test_*.parquet")
    }
    rounds_run = _latest(results_dir, "run-rounds")
    rounds = None
    if rounds_run is not None and (rounds_run / "rounds.csv").exists():
        rounds = pd.read_csv(rounds_run / "rounds.csv").to_dict(orient="records")

    cal = metrics["calibration"]
    _write(
        out_dir / "meta.json",
        {
            "labels": names,
            "tau": cal["tau"],
            "tau_raw": cal["tau_raw"],
            "temperature": cal["temperature"],
            "s1_model": cfg.s1.pretrained,
            "s2_model": cfg.llm.model,
            "prompt_version": cfg.llm.prompt_version,
            "top_k": cfg.llm.top_k,
            "fusion_weight": cfg.llm.fusion_weight,
            "static_run": static_run.name,
            "rounds_run": rounds_run.name if rounds_run else None,
            "price_per_1k_input": cfg.llm.price_per_1k_input,
            "price_per_1k_output": cfg.llm.price_per_1k_output,
        },
    )
    _write(
        out_dir / "results.json",
        {
            "systems": table.to_dict(orient="records"),
            "s1_test": metrics.get("s1_test"),
            "ece_test": [metrics.get("ece_test_before"), metrics.get("ece_test_after")],
            "s1_latency": metrics.get("s1_latency"),
            "sweep": {
                "escalation": sweep["escalation_rate_calibrated"].round(4).tolist(),
                "accuracy": sweep["selective_accuracy_calibrated"].round(4).tolist(),
                "tau": sweep["tau_calibrated"].round(4).tolist(),
            }
            if "escalation_rate_calibrated" in sweep
            else None,
            "probes": _probes(results_dir),
            "rounds": rounds,
        },
    )
    if "Bp" in frames:
        _write(out_dir / "lab.json", _lab_items(frames["Bp"]))
    _write(out_dir / "examples.json", _examples(frames, names))
    log.info("Web data written to %s (static run %s)", out_dir, static_run.name)
    return out_dir
