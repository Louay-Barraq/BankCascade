"""Static experiment on Test: systems A, A', B, B', C, D, E, E' (EXPERIMENTS §3).

All thresholds/temperatures come from Calibration; Test is only used for reporting.
Order matters for speed: B' (every Test item, candidate mode) runs first, so C, D and E —
whose prompts are subsets of B' — are served from the LLM cache.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split

from cascade.config import Config
from cascade.eval.metrics import cascade_metrics, classification_report, cost_saving
from cascade.eval.plots import plot_static
from cascade.llm.client import make_client
from cascade.llm.system2 import System2
from cascade.models.factory import measure_latency
from cascade.pipeline.calibrate import fit_calibration
from cascade.pipeline.cascade import Cascade, decisions_to_frame
from cascade.pipeline.context import (
    get_label_info,
    get_logits,
    get_s1,
    get_splits,
    s1_model_dir,
)
from cascade.routing.router import Router
from cascade.routing.thresholds import sweep_thresholds
from cascade.uncertainty.calibration import reliability_bins
from cascade.uncertainty.features import compute_features
from cascade.utils import create_run_dir, get_logger

OTHER_TRUST_RULE = {
    "self_confidence": "agreement",
    "agreement": "self_confidence",
    "fusion": "agreement",
}

log = get_logger(__name__)


def _single_system(name: str, logits: np.ndarray, gold: np.ndarray, latency: dict) -> dict:
    rep = classification_report(gold, logits, 5)
    return {
        "system": name,
        "accuracy_decided": rep["accuracy"],
        "macro_f1_decided": rep["macro_f1"],
        "accuracy_deferred_wrong": rep["accuracy"],
        "s1_coverage": 1.0,
        "escalation_rate": 0.0,
        "deferral_rate": 0.0,
        "cost_per_1k_usd": 0.0,
        "latency_mean_ms": latency.get("latency_mean_ms", float("nan")),
        "top5_accuracy": rep["top5_accuracy"],
    }


def _llm_only_subset(test: pd.DataFrame, cfg: Config) -> pd.DataFrame:
    n = cfg.eval.llm_only_max_items
    if n is None or n >= len(test):
        return test
    sub, _ = train_test_split(test, train_size=n, stratify=test["label"], random_state=cfg.seed)
    return sub.sort_values("id")


def run_static(cfg: Config) -> Path:
    """Run every static system and write ``results/<run_id>/``. Returns the run folder."""
    run_dir = create_run_dir(cfg, "run-static")
    splits = get_splits(cfg)
    calib, test = splits.calib, splits.test
    y_cal, y_test = calib["label"].to_numpy(), test["label"].to_numpy()

    # ---- System 1 + calibration (Calibration split only) ----
    tf_name = cfg.s1.model if cfg.s1.model != "tfidf" else "distilbert"  # transformer S1 (A′)
    logits_cal = get_logits(cfg, calib, "calib", tf_name)
    logits_test = get_logits(cfg, test, "test", tf_name)
    cal, tables = fit_calibration(cfg, logits_cal, y_cal)
    cal.save(s1_model_dir(cfg, tf_name))
    for name, table in tables.items():
        table.to_csv(run_dir / f"{name}.csv", index=False)
    log.info(
        "T=%.3f τ=%.4f τ_raw=%.4f ECE %.4f→%.4f (calib)",
        cal.temperature,
        cal.tau,
        cal.tau_raw,
        cal.ece_before,
        cal.ece_after,
    )

    s1 = get_s1(cfg, tf_name)
    s1_lat = measure_latency(s1, calib["text"].tolist()[: cfg.s1.latency_samples])
    raw_t = compute_features(logits_test, 1.0, cfg.llm.top_k)
    cal_t = compute_features(logits_test, cal.temperature, cfg.llm.top_k)
    correct_t = cal_t.pred == y_test
    bins = cfg.calibration.ece_bins
    reliability_bins(raw_t.probs, y_test, bins).to_csv(
        run_dir / "reliability_before.csv", index=False
    )
    reliability_bins(cal_t.probs, y_test, bins).to_csv(
        run_dir / "reliability_after.csv", index=False
    )
    n_grid = cfg.eval.tau_grid_points
    sweep_cal = sweep_thresholds(cal_t.max_prob, correct_t, n_grid).add_suffix("_calibrated")
    sweep_raw = sweep_thresholds(raw_t.max_prob, correct_t, n_grid).add_suffix("_raw")
    pd.concat([sweep_cal, sweep_raw], axis=1).to_csv(run_dir / "threshold_sweep.csv", index=False)

    rows: list[dict] = []
    systems: dict[str, dict] = {}
    frames: dict[str, pd.DataFrame] = {}

    # ---- A, A' ----
    try:
        tfidf_logits = get_logits(cfg, test, "test", "tfidf")
        tfidf = get_s1(cfg, "tfidf")
        rows.append(
            _single_system(
                "A TF-IDF",
                tfidf_logits,
                y_test,
                measure_latency(tfidf, calib["text"].tolist()[: cfg.s1.latency_samples]),
            )
        )
    except FileNotFoundError:
        log.warning("No TF-IDF model — skipping baseline A (run train-s1 --model tfidf).")
    rows.append(_single_system("A' DistilBERT", logits_test, y_test, s1_lat))

    labels = get_label_info(cfg, splits)
    s2 = System2(
        cfg.llm, make_client(cfg.llm), labels, Path(cfg.paths.artifacts_dir) / "llm_cache", cfg.seed
    )
    router = Router(cal.tau, cfg.routing.min_margin)
    s1_ms = s1_lat["latency_mean_ms"]

    def run(
        name: str,
        casc: Cascade,
        df: pd.DataFrame,
        logits: np.ndarray,
        mask: np.ndarray | None = None,
        uses_s1: bool = True,
    ) -> dict:
        log.info("Running system %s on %d items", name, len(df))
        decisions = casc.process(
            df, logits=logits, escalate_mask=mask, s1_latency_ms=s1_ms if uses_s1 else 0.0
        )
        frame = decisions_to_frame(decisions, gold=df["label"])
        slug = name.split()[0].replace("'", "p")
        frame.to_parquet(run_dir / f"predictions_test_{slug}.parquet", index=False)
        frames[name] = frame
        m = cascade_metrics(frame) | {"system": name}
        systems[name] = m
        rows.append(m)
        return m

    # ---- B', B (LLM only) ----
    if cfg.eval.run_llm_only:
        sub = _llm_only_subset(test, cfg)
        idx = test.index.get_indexer(sub.index)
        all_esc = np.ones(len(sub), dtype=bool)
        run(
            "B' LLM-only (S1 top-k)",
            Cascade(
                None, cal.temperature, router, s2, cfg.llm.top_k, concurrency=cfg.llm.concurrency
            ),
            sub,
            logits_test[idx],
            all_esc,
        )
        if cfg.eval.run_llm_only_full:  # False: B is taken from an earlier run (D-018)
            run(
                "B LLM-only (full labels)",
                Cascade(
                    None,
                    cal.temperature,
                    router,
                    s2,
                    cfg.llm.top_k,
                    llm_mode="full",
                    concurrency=cfg.llm.concurrency,
                ),
                sub,
                logits_test[idx],
                all_esc,
                uses_s1=False,  # full-label prompt needs no S1 pass → no S1 latency
            )

    # ---- E calibrated cascade, D raw cascade, C random escalation ----
    m_e = run(
        "E Calibrated cascade",
        Cascade(None, cal.temperature, router, s2, cfg.llm.top_k, concurrency=cfg.llm.concurrency),
        test,
        logits_test,
    )
    run(
        "D Raw-confidence cascade",
        Cascade(
            None,
            1.0,
            Router(cal.tau_raw, cfg.routing.min_margin),
            s2,
            cfg.llm.top_k,
            concurrency=cfg.llm.concurrency,
        ),
        test,
        logits_test,
    )
    # E' — same cascade, the other trust rule (D-014). Same prompts → served from the cache.
    alt_rule = OTHER_TRUST_RULE[cfg.llm.trust_rule]
    s2_alt = System2(
        cfg.llm.model_copy(update={"trust_rule": alt_rule}),
        s2.client,
        labels,
        Path(cfg.paths.artifacts_dir) / "llm_cache",
        cfg.seed,
    )
    run(
        f"E' Calibrated cascade ({alt_rule} rule)",
        Cascade(
            None, cal.temperature, router, s2_alt, cfg.llm.top_k, concurrency=cfg.llm.concurrency
        ),
        test,
        logits_test,
    )
    # E'', E''' - fusion trust rule (D-018): same cached LLM answers, no extra calls.
    if cfg.eval.fusion_variants:
        variants: list[tuple[str, float | None]] = [("E'' Calibrated cascade (fusion rule)", None)]
        if cfg.eval.fusion_budget_min_score is not None:
            variants.append(
                ("E''' Calibrated cascade (fusion + 5 % budget)", cfg.eval.fusion_budget_min_score)
            )
        for name, min_score in variants:
            s2_f = System2(
                cfg.llm.model_copy(update={"trust_rule": "fusion", "fusion_min_score": min_score}),
                s2.client,
                labels,
                Path(cfg.paths.artifacts_dir) / "llm_cache",
                cfg.seed,
            )
            run(
                name,
                Cascade(
                    None,
                    cal.temperature,
                    router,
                    s2_f,
                    cfg.llm.top_k,
                    concurrency=cfg.llm.concurrency,
                ),
                test,
                logits_test,
            )
    rng = np.random.default_rng(cfg.seed)
    n_esc = int(round(m_e["escalation_rate"] * len(test)))
    mask = np.zeros(len(test), dtype=bool)
    mask[rng.choice(len(test), size=n_esc, replace=False)] = True
    run(
        "C Random escalation",
        Cascade(None, cal.temperature, router, s2, cfg.llm.top_k, concurrency=cfg.llm.concurrency),
        test,
        logits_test,
        mask,
    )

    # ---- same-subsample rows: compare B/B' with A'/E/E' on exactly the same items ----
    if cfg.eval.run_llm_only and len(sub) < len(test):
        ids = set(sub["id"])
        rows.append(
            _single_system(
                "A' DistilBERT [B subsample]", logits_test[idx], sub["label"].to_numpy(), s1_lat
            )
        )
        for name in [n for n in frames if n.startswith("E")]:
            f = frames[name]
            m = cascade_metrics(f[f["id"].isin(ids)].reset_index(drop=True))
            rows.append(m | {"system": f"{name} [B subsample]"})

    # ---- tables ----
    table = pd.DataFrame(rows).set_index("system")
    b_key = "B LLM-only (full labels)"
    if b_key in systems:
        table["cost_saving_vs_B"] = [
            cost_saving(c, systems[b_key]["cost_per_1k_usd"]) for c in table["cost_per_1k_usd"]
        ]
    table.to_csv(run_dir / "main_table.csv")
    metrics = {
        "calibration": cal.__dict__,
        "s1_test": classification_report(y_test, logits_test, cfg.llm.top_k),
        "ece_test_before": float(_ece(raw_t.probs, y_test, bins)),
        "ece_test_after": float(_ece(cal_t.probs, y_test, bins)),
        "s1_latency": s1_lat,
        "systems": systems,
        "llm_cache": {"hits": s2.cache.hits, "misses": s2.cache.misses},
    }
    (run_dir / "metrics.json").write_text(json.dumps(metrics, indent=2, default=float))
    plot_static(run_dir)
    log.info("Main table:\n%s", table.round(4).to_string())
    log.info("Results in %s", run_dir)
    return run_dir


def _ece(probs: np.ndarray, labels: np.ndarray, bins: int) -> float:
    from cascade.uncertainty.calibration import ece

    return ece(probs, labels, bins)
