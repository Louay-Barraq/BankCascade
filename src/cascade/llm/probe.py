"""Day-2 feasibility probe (EXPERIMENTS §2): is the LLM better than S1 where S1 is unsure?

Uses Calibration items only (prompt development is allowed there, never on Test).
"""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd
from tqdm import tqdm

from cascade.config import Config
from cascade.llm.client import make_client
from cascade.llm.system2 import System2
from cascade.pipeline.context import get_label_info, get_logits, get_splits
from cascade.uncertainty.features import compute_features
from cascade.utils import create_run_dir, get_logger

log = get_logger(__name__)


def _mode_metrics(df: pd.DataFrame, prefix: str) -> dict[str, float]:
    answered = df[f"{prefix}_label"].notna()
    trusted = df[f"{prefix}_trusted"]
    return {
        f"{prefix}_accuracy": float((df[f"{prefix}_label"] == df["gold"]).mean()),
        f"{prefix}_invalid_rate": float((~df[f"{prefix}_valid"]).mean()),
        f"{prefix}_none_rate": float(df[f"{prefix}_none"].mean()),
        f"{prefix}_accuracy_answered": float(
            (df.loc[answered, f"{prefix}_label"] == df.loc[answered, "gold"]).mean()
        )
        if answered.any()
        else float("nan"),
        f"{prefix}_trusted_rate": float(trusted.mean()),
        f"{prefix}_accuracy_trusted": float(
            (df.loc[trusted, f"{prefix}_label"] == df.loc[trusted, "gold"]).mean()
        )
        if trusted.any()
        else float("nan"),
        f"{prefix}_latency_mean_ms": float(df[f"{prefix}_latency_ms"].mean()),
    }


def complementarity(df: pd.DataFrame) -> dict[str, float | int]:
    """How S1 and the candidate-mode LLM err on the same items (needs the ``cand_*`` columns)."""
    s1 = df["s1_label"] == df["gold"]
    llm = df["cand_label"] == df["gold"]
    agree = df["cand_label"] == df["s1_label"]
    return {
        "both_right": int((s1 & llm).sum()),
        "s1_only_right": int((s1 & ~llm).sum()),
        "llm_only_right": int((~s1 & llm).sum()),
        "both_wrong": int((~s1 & ~llm).sum()),
        "oracle_accuracy": float((s1 | llm).mean()),
        "agree_rate": float(agree.mean()),
        "accuracy_when_agree": float(s1[agree].mean()) if agree.any() else float("nan"),
        "s1_accuracy_when_disagree": float(s1[~agree].mean()) if (~agree).any() else float("nan"),
        "llm_accuracy_when_disagree": float(llm[~agree].mean()) if (~agree).any() else float("nan"),
    }


def run_probe(cfg: Config, n: int, modes: tuple[str, ...] = ("candidates", "full")) -> dict:
    """Run S1 + LLM on the ``n`` lowest-confidence Calibration items; write a run folder."""
    splits = get_splits(cfg)
    calib = splits.calib
    logits = get_logits(cfg, calib, "calib")
    feats = compute_features(logits, 1.0, cfg.llm.top_k)  # T doesn't change the ranking
    idx = np.argsort(feats.max_prob, kind="stable")[:n]
    items = calib.iloc[idx].reset_index(drop=True)

    labels = get_label_info(cfg, splits)
    s2 = System2(
        cfg.llm, make_client(cfg.llm), labels, cfg.paths.artifacts_dir / "llm_cache", cfg.seed
    )
    run_dir = create_run_dir(cfg, "llm-probe")

    def probe_one(j: int) -> dict:
        item = items.iloc[j]
        i = idx[j]
        topk = feats.topk[i].tolist()
        row = {
            "id": item["id"],
            "text": item["text"],
            "gold": int(item["label"]),
            "s1_label": int(feats.pred[i]),
            "s1_conf": float(feats.max_prob[i]),
            "gold_in_topk": int(item["label"]) in topk,
        }
        for mode in modes:
            res = s2.classify(item["id"], item["text"], topk, mode=mode)
            p = "cand" if mode == "candidates" else "full"
            row |= {
                f"{p}_label": res.label,
                f"{p}_valid": res.valid,
                f"{p}_trusted": res.trusted,
                f"{p}_none": res.none_of_these,
                f"{p}_latency_ms": res.latency_ms,
                f"{p}_rationale": res.rationale,
            }
        return row

    # Parallel requests (llm.concurrency); map() keeps the original item order.
    with ThreadPoolExecutor(max_workers=cfg.llm.concurrency) as pool:
        rows = list(
            tqdm(pool.map(probe_one, range(len(items))), total=len(items), desc="llm-probe")
        )

    df = pd.DataFrame(rows)
    df.to_csv(run_dir / "probe.csv", index=False)
    metrics: dict[str, float | int | str | bool] = {
        "n": len(df),
        "llm_model": cfg.llm.model,
        "top_k": cfg.llm.top_k,
        "s1_accuracy": float((df["s1_label"] == df["gold"]).mean()),
        f"s1_top{cfg.llm.top_k}_recall": float(df["gold_in_topk"].mean()),
        "s1_conf_max_in_probe": float(df["s1_conf"].max()),
        "cache_hits": s2.cache.hits,
        "cache_misses": s2.cache.misses,
    }
    for mode in modes:
        metrics |= _mode_metrics(df, "cand" if mode == "candidates" else "full")
    if "candidates" in modes:
        metrics["complementarity"] = complementarity(df)
        metrics["go"] = bool(metrics["cand_accuracy"] > metrics["s1_accuracy"])
    (run_dir / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")

    log.info("Probe results (%s):\n%s", run_dir, json.dumps(metrics, indent=2))
    if "go" in metrics:
        log.info(
            "GO/NO-GO: %s — record it in docs/DECISIONS.md", "GO" if metrics["go"] else "NO-GO"
        )
    return metrics
