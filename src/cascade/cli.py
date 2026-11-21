"""Command-line entry point: ``python -m cascade.cli <command> --config config/default.yaml``."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

from cascade.config import Config, load_config
from cascade.utils import get_logger, set_seed, use_utf8_console

use_utf8_console()

app = typer.Typer(add_completion=False, no_args_is_help=True, help=__doc__)
log = get_logger("cascade.cli")

ConfigOpt = Annotated[Path, typer.Option("--config", "-c", help="YAML config file.")]
SetOpt = Annotated[
    list[str] | None,
    typer.Option("--set", "-s", help="Override a config value, e.g. --set llm.top_k=3."),
]
DEFAULT_CONFIG = Path("config/default.yaml")


def _setup(config: Path, overrides: list[str] | None) -> Config:
    """Load config and seed everything — called at the start of every command."""
    cfg = load_config(config, overrides)
    set_seed(cfg.seed)
    return cfg


def _todo(task: str) -> None:
    log.error("Not implemented yet (%s in docs/TASKS.md).", task)
    raise typer.Exit(code=1)


@app.command("prepare-data")
def prepare_data(config: ConfigOpt = DEFAULT_CONFIG, set_: SetOpt = None) -> None:
    """Download BANKING77, cache it in data/raw and build Train/Calib/Stream/Test splits."""
    from cascade.data.load import load_banking77
    from cascade.data.splits import make_splits, save_splits, splits_dir

    cfg = _setup(config, set_)
    train, test, names = load_banking77(Path(cfg.paths.data_dir) / "raw")
    log.info("train=%d test=%d labels=%d", len(train), len(test), len(names))
    splits = make_splits(train, test, cfg.data, cfg.seed)
    save_splits(splits, splits_dir(cfg), names)


@app.command("train-s1")
def train_s1(
    config: ConfigOpt = DEFAULT_CONFIG,
    set_: SetOpt = None,
    model: Annotated[str | None, typer.Option(help="transformer name or tfidf")] = None,
) -> None:
    """Train System 1 on Train (early stopping on a dev slice of Train)."""
    import json

    from cascade.data.splits import assert_splits_disjoint, make_dev_split
    from cascade.eval.metrics import classification_report
    from cascade.models.factory import build_model, measure_latency
    from cascade.pipeline.context import get_splits, s1_model_dir, save_logits
    from cascade.utils import create_run_dir, log_duration

    cfg = _setup(config, set_)
    name = model or cfg.s1.model
    splits = get_splits(cfg)
    assert_splits_disjoint(splits)
    fit_df, dev_df = make_dev_split(splits.train, cfg.s1.dev_frac_of_train, cfg.seed)
    run_dir = create_run_dir(cfg, f"train-s1-{name}")

    clf = build_model(cfg, name)
    with log_duration(f"training {name} on {len(fit_df)} items"):
        clf.fit(
            fit_df["text"].tolist(),
            fit_df["label"].tolist(),
            dev_df["text"].tolist(),
            dev_df["label"].tolist(),
        )
    out = s1_model_dir(cfg, name)
    clf.save(out)

    metrics: dict[str, object] = {"model": name, "n_fit": len(fit_df), "n_dev": len(dev_df)}
    for split in ("calib", "stream", "test"):
        df = getattr(splits, split)
        logits = clf.predict_logits(df["text"].tolist())
        save_logits(out, split, df["id"], logits)
        if split == "calib":  # Test numbers are reported by run-static, not here.
            metrics["calib"] = classification_report(df["label"].to_numpy(), logits, cfg.llm.top_k)
    sample = splits.calib["text"].tolist()[: cfg.s1.latency_samples]
    metrics |= measure_latency(clf, sample)
    metrics["history"] = getattr(clf, "history", [])
    (run_dir / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    log.info("Saved model to %s; metrics: %s", out, {k: metrics[k] for k in ("calib",)})
    log.info(
        "Latency (CPU, batch 1): %.1f ms mean, %.1f ms p95",
        metrics["latency_mean_ms"],
        metrics["latency_p95_ms"],
    )


@app.command()
def calibrate(config: ConfigOpt = DEFAULT_CONFIG, set_: SetOpt = None) -> None:
    """Fit temperature scaling + τ on Calibration and report ECE before/after."""
    import json

    from cascade.pipeline.calibrate import fit_calibration
    from cascade.pipeline.context import get_logits, get_splits, s1_model_dir
    from cascade.utils import create_run_dir

    cfg = _setup(config, set_)
    calib = get_splits(cfg).calib
    result, tables = fit_calibration(cfg, get_logits(cfg, calib, "calib"), calib["label"])
    result.save(s1_model_dir(cfg))
    run_dir = create_run_dir(cfg, "calibrate")
    for name, table in tables.items():
        table.to_csv(run_dir / f"{name}.csv", index=False)
    (run_dir / "metrics.json").write_text(json.dumps(result.__dict__, indent=2))
    log.info("Calibration: %s", json.dumps(result.__dict__, indent=2))


@app.command("llm-probe")
def llm_probe(
    config: ConfigOpt = DEFAULT_CONFIG,
    set_: SetOpt = None,
    n: Annotated[int, typer.Option(help="Lowest-confidence Calibration items to probe.")] = 200,
    modes: Annotated[
        str, typer.Option(help="Comma-separated LLM modes: candidates, full (slow).")
    ] = "candidates,full",
) -> None:
    """Day-2 go/no-go: LLM vs S1 on the n least confident Calibration items."""
    from cascade.llm.probe import run_probe

    mode_list = tuple(m.strip() for m in modes.split(",") if m.strip())
    bad = set(mode_list) - {"candidates", "full"}
    if not mode_list or bad:
        raise typer.BadParameter(f"unknown mode(s): {sorted(bad) or modes!r}")
    cfg = _setup(config, set_)
    run_probe(cfg, n, mode_list)


@app.command("export-ft-data")
def export_ft_data(config: ConfigOpt = DEFAULT_CONFIG, set_: SetOpt = None) -> None:
    """Write QLoRA fine-tuning data for the System 2 LLM (Train only; D-016)."""
    import json

    from cascade.data.splits import assert_splits_disjoint, make_dev_split
    from cascade.llm.finetune_data import build_records, write_jsonl
    from cascade.pipeline.context import get_label_info, get_s1, get_splits

    cfg = _setup(config, set_)
    splits = get_splits(cfg)
    assert_splits_disjoint(splits)
    fit_df, dev_df = make_dev_split(splits.train, cfg.s1.dev_frac_of_train, cfg.seed)
    labels = get_label_info(cfg, splits)  # descriptions/examples per the config's prompt
    s1 = get_s1(cfg, cfg.finetune.negatives_model)
    out = cfg.finetune.output_dir
    summary: dict[str, object] = {"prompt_version": cfg.llm.prompt_version}
    for name, df in (("train", fit_df), ("val", dev_df)):
        logits = s1.predict_logits(df["text"].tolist())
        recs = build_records(df, logits, labels, cfg.llm.top_k, cfg.finetune.none_rate, cfg.seed)
        write_jsonl(recs, out / f"{name}.jsonl")
        summary[name] = len(recs)
    (out / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    log.info("Fine-tuning data in %s: %s", out, summary)


@app.command("export-web-data")
def export_web_data_cmd(
    config: ConfigOpt = DEFAULT_CONFIG,
    set_: SetOpt = None,
    run: Annotated[str | None, typer.Option(help="run-static folder (default: latest)")] = None,
) -> None:
    """Write app/web/data/*.json from results/ for the web app (read-only)."""
    from pathlib import Path

    from cascade.web.export import export_web_data

    cfg = _setup(config, set_)
    export_web_data(cfg, Path(run) if run else None)


@app.command("serve")
def serve_cmd(
    config: ConfigOpt = DEFAULT_CONFIG,
    set_: SetOpt = None,
    port: Annotated[int, typer.Option(help="Port on 127.0.0.1")] = 8000,
    live: Annotated[bool, typer.Option(help="Load S1 + LLM for live classification")] = True,
) -> None:
    """Serve the web app (app/web) with a live /api/classify endpoint."""
    from cascade.web.server import serve

    cfg = _setup(config, set_)
    serve(cfg, port=port, live=live)


@app.command("run-static")
def run_static(config: ConfigOpt = DEFAULT_CONFIG, set_: SetOpt = None) -> None:
    """Run baselines A, A', B, B', C, D, E on Test (thresholds from Calibration)."""
    from cascade.eval.baselines import run_static as _run_static

    _run_static(_setup(config, set_))


@app.command("run-rounds")
def run_rounds(
    config: ConfigOpt = DEFAULT_CONFIG,
    set_: SetOpt = None,
    label_source: Annotated[str | None, typer.Option(help="llm | gold")] = None,
) -> None:
    """Run the learning loop for data.rounds rounds (label source llm, or gold = Exp. G)."""
    from cascade.loop.rounds import run_rounds as _run_rounds

    overrides = list(set_ or [])
    if label_source is not None:
        overrides.append(f"loop.label_source={label_source}")
    _run_rounds(_setup(config, overrides))


@app.command()
def plots(
    run: Annotated[Path, typer.Option(help="results/<run_id> folder.")],
    compare: Annotated[
        Path | None, typer.Option(help="Another run-rounds folder to overlay (F vs G).")
    ] = None,
) -> None:
    """Regenerate all charts for a finished run."""
    from cascade.eval.plots import plot_rounds, plot_static

    if (run / "threshold_sweep.csv").exists():
        plot_static(run)
    elif (run / "rounds.csv").exists():
        plot_rounds(run, {compare.name.split("run-rounds-")[-1]: compare} if compare else None)
    else:
        log.error("%s has neither threshold_sweep.csv nor rounds.csv", run)
        raise typer.Exit(code=1)


@app.command()
def predict(
    text: Annotated[str, typer.Argument(help="Customer message to classify.")],
    config: ConfigOpt = DEFAULT_CONFIG,
    set_: SetOpt = None,
) -> None:
    """Classify one message through the cascade and print the path taken."""
    import pandas as pd

    from cascade.pipeline.context import build_cascade

    cfg = _setup(config, set_)
    casc, labels, cal = build_cascade(cfg)
    d = casc.process(pd.DataFrame({"id": ["cli"], "text": [text]}), progress=False)[0]
    name = labels.names[d.label] if d.label is not None else "— (deferred to human)"
    typer.echo(f"intent    : {name}")
    typer.echo(f"route     : {d.route.value}   (τ = {cal.tau:.3f}, T = {cal.temperature:.2f})")
    typer.echo(
        f"S1        : {labels.names[d.s1_label]}  conf={d.s1_conf:.3f}  margin={d.s1_margin:.3f}"
    )
    typer.echo("S1 top-k  : " + ", ".join(labels.names[i] for i in d.s1_topk))
    if d.llm_rationale or d.defer_reason:
        typer.echo(f"LLM       : {d.llm_rationale}  [{d.defer_reason or 'accepted'}]")
    typer.echo(f"latency   : {d.latency_ms:.0f} ms")


if __name__ == "__main__":
    app()
