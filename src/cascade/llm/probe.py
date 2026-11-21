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
from cascade.pipeline.calibrate import CALIBRATION_FILE, CalibrationResult
from cascade.pipeline.context import get_label_info, get_logits, get_splits, s1_model_dir
from cascade.routing.fusion import fusion_decision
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


def trust_columns(df: pd.DataFrame) -> dict[str, pd.Series]:
    """Which escalated items each trust rule would accept (candidate mode, one sample).

    ``self_confidence``: valid, not ``none_of_these``, confidence ≠ low (LLM_PROMPT §6).
    ``agreement``: the LLM's label equals S1's top-1 label.
    """
    answered = df["cand_label"].notna()
    return {
        "self_confidence": answered & (df["cand_confidence"] != "low"),
        "agreement": answered & (df["cand_label"] == df["s1_label"]),
    }


def cascade_estimate(
    df: pd.DataFrame, n_total: int, rest_correct: int
) -> dict[str, dict[str, float]]:
    """Cascade-level metrics on the whole split when the probed items are the escalated ones.

    Items outside the probe are accepted with S1's label (``rest_correct`` of them right);
    probed items are decided by the LLM if the trust rule accepts them, otherwise deferred
    (deferred ≠ correct). Only meaningful when ``n`` equals the escalated count at τ.
    """
    n_rest = n_total - len(df)
    llm_right = df["cand_label"] == df["gold"]
    out: dict[str, dict[str, float]] = {}
    for rule, accepted in trust_columns(df).items():
        decided = n_rest + int(accepted.sum())
        correct = rest_correct + int((accepted & llm_right).sum())
        out[rule] = {
            "coverage": decided / n_total,
            "deferral_rate": 1 - decided / n_total,
            "accuracy_on_decided": correct / decided,
            "accuracy_escalated_decided": float(llm_right[accepted].mean())
            if accepted.any()
            else float("nan"),
            "correct_over_all": correct / n_total,
        }
    s1_right = int((df["s1_label"] == df["gold"]).sum())
    out["s1_only"] = {
        "coverage": 1.0,
        "deferral_rate": 0.0,
        "accuracy_on_decided": (rest_correct + s1_right) / n_total,
        "accuracy_escalated_decided": s1_right / len(df),
        "correct_over_all": (rest_correct + s1_right) / n_total,
    }
    return out


def fusion_estimate(
    df: pd.DataFrame,
    n_total: int,
    rest_correct: int,
    weight: float,
    budget: float = 0.0,
) -> dict[str, float]:
    """Cascade-level metrics for the fusion rule (D-018) on the probed (= escalated) items.

    Needs columns ``s1_prob`` (calibrated top-1 probability) and ``s1_prob_llm`` (calibrated
    probability of the LLM's label, NaN when none). ``budget`` = share of ALL ``n_total`` items
    allowed to go to humans: the lowest-scoring items are deferred and the score threshold
    (``min_score``) that does this is returned, to be used as ``llm.fusion_min_score``.
    """
    labels, scores = [], []
    for s1, p1, llm, pl in zip(
        df["s1_label"], df["s1_prob"], df["cand_label"], df["s1_prob_llm"], strict=True
    ):
        ok = not (pd.isna(llm) or pd.isna(pl))
        lab, sc = fusion_decision(
            int(s1), float(p1), int(llm) if ok else None, float(pl) if ok else None, weight
        )
        labels.append(lab)
        scores.append(sc)
    labels_a, scores_a = np.asarray(labels), np.asarray(scores)
    k = int(round(budget * n_total))
    order = np.argsort(scores_a, kind="stable")
    decided_mask = np.ones(len(df), dtype=bool)
    decided_mask[order[:k]] = False
    right = (labels_a == df["gold"].to_numpy()) & decided_mask
    n_rest = n_total - len(df)
    decided = n_rest + int(decided_mask.sum())
    correct = rest_correct + int(right.sum())
    return {
        "coverage": decided / n_total,
        "deferral_rate": 1 - decided / n_total,
        "accuracy_on_decided": correct / decided,
        "accuracy_escalated_decided": float(right.sum() / max(decided_mask.sum(), 1)),
        "correct_over_all": correct / n_total,
        "min_score": float(scores_a[order[k]]) if 0 < k < len(df) else float("nan"),
    }


def run_probe(cfg: Config, n: int, modes: tuple[str, ...] = ("candidates", "full")) -> dict:
    """Run S1 + LLM on the ``n`` lowest-confidence Calibration items; write a run folder."""
    splits = get_splits(cfg)
    calib = splits.calib
    logits = get_logits(cfg, calib, "calib")
    feats = compute_features(logits, 1.0, cfg.llm.top_k)  # T doesn't change the ranking
    cal_path = s1_model_dir(cfg)
    has_cal = (cal_path / CALIBRATION_FILE).exists()
    temperature = CalibrationResult.load(cal_path).temperature if has_cal else 1.0
    probs_cal = compute_features(logits, temperature, cfg.llm.top_k).probs  # for fusion (D-018)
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
            "s1_prob": float(probs_cal[i].max()),
        }
        for mode in modes:
            res = s2.classify(item["id"], item["text"], topk, mode=mode)
            p = "cand" if mode == "candidates" else "full"
            row |= {
                f"{p}_label": res.label,
                f"{p}_valid": res.valid,
                f"{p}_trusted": res.trusted,
                f"{p}_none": res.none_of_these,
                f"{p}_confidence": res.confidence,
                f"{p}_latency_ms": res.latency_ms,
                f"{p}_rationale": res.rationale,
            }
            if mode == "candidates":
                row["s1_prob_llm"] = (
                    float(probs_cal[i, res.label]) if res.label is not None else float("nan")
                )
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
        rest = np.setdiff1d(np.arange(len(calib)), idx)
        rest_correct = int((feats.pred[rest] == calib["label"].to_numpy()[rest]).sum())
        metrics["calib_n"] = len(calib)
        metrics["cascade_estimate"] = cascade_estimate(df, len(calib), rest_correct)
        w = cfg.llm.fusion_weight
        metrics["cascade_estimate"]["fusion"] = fusion_estimate(df, len(calib), rest_correct, w)
        metrics["cascade_estimate"]["fusion_5pct"] = fusion_estimate(
            df, len(calib), rest_correct, w, budget=0.05
        )
        metrics["go"] = bool(metrics["cand_accuracy"] > metrics["s1_accuracy"])
    (run_dir / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")

    log.info("Probe results (%s):\n%s", run_dir, json.dumps(metrics, indent=2))
    if "go" in metrics:
        log.info(
            "GO/NO-GO: %s — record it in docs/DECISIONS.md", "GO" if metrics["go"] else "NO-GO"
        )
    return metrics
