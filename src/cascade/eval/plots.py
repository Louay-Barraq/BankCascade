"""Charts from EXPERIMENTS §5, generated from the CSV files in a run folder."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

from cascade.utils import get_logger  # noqa: E402

log = get_logger(__name__)
DPI = 150


def _save(fig: plt.Figure, path: Path) -> None:
    fig.tight_layout()
    fig.savefig(path, dpi=DPI)
    plt.close(fig)


def plot_risk_coverage(sweep: pd.DataFrame, out: Path) -> None:
    """Chart 1: selective accuracy vs S1 coverage, raw vs calibrated."""
    fig, ax = plt.subplots(figsize=(5.5, 4))
    for kind in ("raw", "calibrated"):
        ax.plot(sweep[f"coverage_{kind}"], sweep[f"selective_accuracy_{kind}"], label=kind)
    ax.set(xlabel="S1 coverage", ylabel="Selective accuracy", title="Risk–coverage (Test)")
    ax.grid(alpha=0.3)
    ax.legend()
    _save(fig, out)


def plot_tau(sweep: pd.DataFrame, tau: float | None, out: Path) -> None:
    """Chart 2: S1 selective accuracy and escalation rate vs τ (calibrated)."""
    fig, ax1 = plt.subplots(figsize=(5.5, 4))
    ax1.plot(sweep["tau_calibrated"], sweep["selective_accuracy_calibrated"], color="C0")
    ax1.set(xlabel="τ (calibrated confidence)", ylabel="S1 selective accuracy")
    ax2 = ax1.twinx()
    ax2.plot(sweep["tau_calibrated"], sweep["escalation_rate_calibrated"], color="C1")
    ax2.set_ylabel("Escalation rate", color="C1")
    if tau is not None:
        ax1.axvline(tau, color="grey", ls="--", label=f"chosen τ = {tau:.3f}")
        ax1.legend(loc="lower left")
    ax1.grid(alpha=0.3)
    _save(fig, out)


def plot_reliability(before: pd.DataFrame, after: pd.DataFrame, out: Path) -> None:
    """Chart 3: reliability diagram before/after temperature scaling."""
    fig, ax = plt.subplots(figsize=(4.8, 4.5))
    ax.plot([0, 1], [0, 1], color="grey", ls=":", label="perfect")
    for df, name in ((before, "before T"), (after, "after T")):
        d = df[df["count"] > 0]
        ax.plot(d["confidence"], d["accuracy"], marker="o", label=name)
    ax.set(
        xlabel="Confidence", ylabel="Accuracy", title="Reliability (Test)", xlim=(0, 1), ylim=(0, 1)
    )
    ax.grid(alpha=0.3)
    ax.legend()
    _save(fig, out)


def plot_system_comparison(table: pd.DataFrame, out: Path) -> None:
    """Chart 4: accuracy (deferred = wrong), cost per 1k and latency for every system."""
    cols = [
        ("accuracy_deferred_wrong", "Accuracy (deferred = wrong)"),
        ("cost_per_1k_usd", "Est. cost / 1k msgs ($)"),
        ("latency_mean_ms", "Mean latency (ms)"),
    ]
    fig, axes = plt.subplots(1, 3, figsize=(13, 4))
    for ax, (col, title) in zip(axes, cols, strict=True):
        if col in table:
            ax.barh(table.index, table[col], color="C0")
        ax.set_title(title)
        ax.invert_yaxis()
        ax.grid(axis="x", alpha=0.3)
    _save(fig, out)


def plot_static(run_dir: Path) -> None:
    """Regenerate charts 1–4 for a ``run-static`` folder."""
    import json

    plots = run_dir / "plots"
    plots.mkdir(exist_ok=True)
    sweep = pd.read_csv(run_dir / "threshold_sweep.csv")
    tau = None
    metrics_path = run_dir / "metrics.json"
    if metrics_path.exists():
        tau = json.loads(metrics_path.read_text())["calibration"]["tau"]
    plot_risk_coverage(sweep, plots / "1_risk_coverage.png")
    plot_tau(sweep, tau, plots / "2_accuracy_escalation_vs_tau.png")
    plot_reliability(
        pd.read_csv(run_dir / "reliability_before.csv"),
        pd.read_csv(run_dir / "reliability_after.csv"),
        plots / "3_reliability.png",
    )
    table_path = run_dir / "main_table.csv"
    if table_path.exists():
        plot_system_comparison(
            pd.read_csv(table_path, index_col=0), plots / "4_system_comparison.png"
        )
    log.info("Charts written to %s", plots)


def plot_routing_per_round(rounds: pd.DataFrame, out: Path) -> None:
    """Chart 5: stacked % S1 / % LLM / % human on Test for rounds 0..R."""
    s1 = rounds["s1_coverage"]
    human = rounds["deferral_rate"]
    llm = rounds["escalation_rate"] - human
    fig, ax = plt.subplots(figsize=(5.5, 4))
    x = rounds["round"].astype(str)
    ax.bar(x, s1, label="S1")
    ax.bar(x, llm, bottom=s1, label="LLM")
    ax.bar(x, human, bottom=s1 + llm, label="human")
    ax.set(
        xlabel="Round",
        ylabel="Share of Test messages",
        ylim=(0, 1),
        title="Routing distribution per round",
    )
    ax.legend(loc="lower right")
    _save(fig, out)


def plot_learning_progression(runs: dict[str, pd.DataFrame], out: Path) -> None:
    """Chart 6: S1 accuracy, macro-F1 and coverage at fixed target accuracy per round."""
    cols = [
        ("s1_accuracy", "S1 accuracy"),
        ("s1_macro_f1", "S1 macro-F1"),
        ("s1_coverage_at_target_acc", "S1 coverage @ target acc."),
    ]
    fig, axes = plt.subplots(1, 3, figsize=(13, 3.8))
    for ax, (col, title) in zip(axes, cols, strict=True):
        for name, df in runs.items():
            ax.plot(df["round"], df[col], marker="o", label=name)
        ax.set(title=title, xlabel="Round")
        ax.grid(alpha=0.3)
    axes[0].legend()
    _save(fig, out)


def plot_rounds(run_dir: Path, compare: dict[str, Path] | None = None) -> None:
    """Charts 5–6 for a ``run-rounds`` folder; ``compare`` overlays other runs (F vs G)."""
    plots = run_dir / "plots"
    plots.mkdir(exist_ok=True)
    rounds = pd.read_csv(run_dir / "rounds.csv")
    plot_routing_per_round(rounds, plots / "5_routing_per_round.png")
    runs = {run_dir.name.split("run-rounds-")[-1]: rounds}
    for name, path in (compare or {}).items():
        runs[name] = pd.read_csv(path / "rounds.csv")
    plot_learning_progression(runs, plots / "6_learning_progression.png")
    log.info("Round charts written to %s", plots)
