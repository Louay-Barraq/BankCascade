"""Learning loop (FR-A1, A4..A6; TECHNICAL_SPEC §9.3).

round 0: S1 trained on Train → calibrate on Calib → evaluate on Test
round r: process stream chunk r → buffer → select → retrain S1 on Train + selected (all
         rounds so far) → recalibrate on Calib → evaluate on Test (reporting only).
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from cascade.config import Config
from cascade.data.splits import assert_disjoint, assert_splits_disjoint, make_dev_split
from cascade.eval.metrics import cascade_metrics, classification_report
from cascade.eval.plots import plot_rounds
from cascade.llm.client import make_client
from cascade.llm.system2 import System2
from cascade.loop.buffer import Buffer
from cascade.loop.selection import select_cases
from cascade.models.base import Classifier
from cascade.models.factory import build_model, load_model
from cascade.pipeline.calibrate import CalibrationResult, fit_calibration
from cascade.pipeline.cascade import Cascade, decisions_to_frame
from cascade.pipeline.context import get_label_info, get_s1, get_splits
from cascade.routing.router import Router
from cascade.routing.thresholds import tau_for_accuracy
from cascade.uncertainty.features import compute_features
from cascade.utils import create_run_dir, get_logger, log_duration

log = get_logger(__name__)


def _coverage_at_target(
    cfg: Config,
    cal: CalibrationResult,
    logits_cal: np.ndarray,
    y_cal: np.ndarray,
    logits_test: np.ndarray,
) -> float:
    """S1 coverage on Test at the τ that reaches the target accuracy on Calibration."""
    fc = compute_features(logits_cal, cal.temperature)
    tau = tau_for_accuracy(fc.max_prob, fc.pred == y_cal, cfg.routing.target_selective_accuracy)
    ft = compute_features(logits_test, cal.temperature)
    return float((ft.max_prob >= tau).mean())


def _retrain(
    cfg: Config,
    fit_df: pd.DataFrame,
    dev_df: pd.DataFrame,
    extra: pd.DataFrame,
    previous_dir: Path | None,
) -> Classifier:
    if cfg.loop.retrain_from == "previous" and previous_dir is not None:
        model = load_model(previous_dir, cfg.s1.model)
    else:
        model = build_model(cfg)  # fresh from the pretrained checkpoint (D-004)
    texts = fit_df["text"].tolist() + extra["text"].tolist()
    labels = fit_df["label"].tolist() + extra["train_label"].astype(int).tolist()
    model.fit(texts, labels, dev_df["text"].tolist(), dev_df["label"].tolist())
    return model


def run_rounds(cfg: Config) -> Path:
    """Run ``data.rounds`` rounds; write rounds.csv, metrics.json and charts 5–6."""
    run_dir = create_run_dir(cfg, f"run-rounds-{cfg.loop.label_source}")
    run_id = run_dir.name
    models_root = Path(cfg.paths.artifacts_dir) / "models" / "rounds" / run_id
    splits = get_splits(cfg)
    assert_splits_disjoint(splits)
    fit_df, dev_df = make_dev_split(splits.train, cfg.s1.dev_frac_of_train, cfg.seed)
    calib, test = splits.calib, splits.test
    y_cal, y_test = calib["label"].to_numpy(), test["label"].to_numpy()
    gold_stream = dict(zip(splits.stream["id"], splits.stream["label"].astype(int), strict=True))

    labels = get_label_info(cfg, splits)
    s2 = System2(
        cfg.llm, make_client(cfg.llm), labels, Path(cfg.paths.artifacts_dir) / "llm_cache", cfg.seed
    )
    buffer = Buffer(Path(cfg.paths.artifacts_dir) / "buffer.sqlite")

    model: Classifier = get_s1(cfg)  # round-0 model from train-s1
    model_path: Path | None = None
    cal: CalibrationResult | None = None  # set at the end of every round (round 0 first)
    selected_all = pd.DataFrame(columns=["id", "text", "train_label"])
    rows: list[dict] = []
    chunk_rows: list[dict] = []

    for r in range(cfg.data.rounds + 1):
        if r > 0:
            # ---- process the stream chunk with the current cascade ----
            chunk = splits.stream_chunk(r)
            assert cal is not None
            casc = Cascade(
                model,
                cal.temperature,
                Router(cal.tau, cfg.routing.min_margin),
                s2,
                cfg.llm.top_k,
                concurrency=cfg.llm.concurrency,
            )
            decisions = casc.process(chunk)
            chunk_frame = decisions_to_frame(decisions, gold=chunk["label"])
            chunk_rows.append({"round": r} | cascade_metrics(chunk_frame))
            buffer.add(decisions, r, run_id, gold={d.id: gold_stream[d.id] for d in decisions})

            # ---- selection (gold column only read in Experiment G) ----
            esc = buffer.escalations(run_id, r)
            sel = select_cases(
                esc, cfg.loop.min_margin_sel, cfg.loop.per_class_cap, cfg.loop.label_source
            )
            buffer.mark_selected(sel["id"].tolist(), run_id)
            selected_all = pd.concat(
                [selected_all, sel[["id", "text", "train_label"]]], ignore_index=True
            )
            assert set(selected_all["id"]) <= set(splits.stream["id"]), "selected ⊄ stream"
            assert_disjoint(
                fit_df["id"],
                dev_df["id"],
                selected_all["id"],
                calib["id"],
                test["id"],
                names=["fit", "dev", "selected", "calib", "test"],
            )

            # ---- retrain + save (free the LLM's VRAM first on small GPUs) ----
            unload = getattr(s2.client, "unload", None)
            if callable(unload):
                unload()
            with log_duration(f"round {r} retraining on {len(fit_df) + len(selected_all)}"):
                model = _retrain(cfg, fit_df, dev_df, selected_all, model_path)
            model_path = models_root / f"r{r}"
            model.save(model_path)

        # ---- recalibrate on Calibration, evaluate on Test (reporting only) ----
        logits_cal = model.predict_logits(calib["text"].tolist())
        logits_test = model.predict_logits(test["text"].tolist())
        cal, _ = fit_calibration(cfg, logits_cal, y_cal)
        casc = Cascade(
            None,
            cal.temperature,
            Router(cal.tau, cfg.routing.min_margin),
            s2,
            cfg.llm.top_k,
            concurrency=cfg.llm.concurrency,
        )
        frame = decisions_to_frame(casc.process(test, logits=logits_test), gold=test["label"])
        frame.to_parquet(run_dir / f"predictions_test_round{r}.parquet", index=False)
        m = cascade_metrics(frame)
        s1_rep = classification_report(y_test, logits_test, cfg.llm.top_k)
        n_sel = len(selected_all)
        noise = float("nan")
        if n_sel:
            gold_sel = selected_all["id"].map(gold_stream).to_numpy()
            noise = float((selected_all["train_label"].astype(int).to_numpy() != gold_sel).mean())
        row = {
            "round": r,
            "train_size": len(fit_df) + n_sel,
            "selected_cum": n_sel,
            "llm_label_noise": noise,
            "temperature": cal.temperature,
            "tau": cal.tau,
            "ece_calib_after": cal.ece_after,
            "s1_accuracy": s1_rep["accuracy"],
            "s1_macro_f1": s1_rep["macro_f1"],
            "s1_coverage": m["s1_coverage"],
            "s1_coverage_at_target_acc": _coverage_at_target(
                cfg, cal, logits_cal, y_cal, logits_test
            ),
            "escalation_rate": m["escalation_rate"],
            "deferral_rate": m["deferral_rate"],
            "cascade_accuracy_decided": m["accuracy_decided"],
            "cascade_accuracy_deferred_wrong": m["accuracy_deferred_wrong"],
            "cost_per_1k_usd": m["cost_per_1k_usd"],
        }
        rows.append(row)
        log.info(
            "Round %d: %s",
            r,
            {k: round(v, 4) if isinstance(v, float) else v for k, v in row.items()},
        )
        pd.DataFrame(rows).to_csv(run_dir / "rounds.csv", index=False)  # save as we go

    pd.DataFrame(chunk_rows).to_csv(run_dir / "stream_chunks.csv", index=False)
    summary = {
        "label_source": cfg.loop.label_source,
        "rounds": rows,
        "stream_chunks": chunk_rows,
        "llm_cache": {"hits": s2.cache.hits, "misses": s2.cache.misses},
    }
    (run_dir / "metrics.json").write_text(json.dumps(summary, indent=2, default=float))
    buffer.close()
    plot_rounds(run_dir)
    log.info("Results in %s", run_dir)
    return run_dir
