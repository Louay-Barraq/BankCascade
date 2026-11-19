"""Streamlit demo (FR-UI1, FR-UI2): classify a message and browse experiment results.

Thin by design: it loads the trained S1 + calibration from ``artifacts/`` and results from
``results/``. No training logic here. Run with ``streamlit run app/streamlit_app.py``.
"""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pandas as pd
import streamlit as st

from cascade.config import Config, load_config
from cascade.pipeline.cascade import Decision
from cascade.pipeline.context import build_cascade
from cascade.routing.router import Route
from cascade.utils import set_seed, sha256_text

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "config" / "default.yaml"

EXAMPLES = [
    "I still haven't received my new card, when will it arrive?",
    "My transfer was cancelled but the money still hasn't come back.",
    "Why was I charged a fee for withdrawing cash?",
    "I think someone used my card without my permission",
    "Can I get my salary paid in a different currency?",
]
ROUTE_STYLE = {
    Route.S1: ("S1 · DistilBERT", "green", "Calibrated confidence ≥ τ — answered instantly."),
    Route.LLM: ("S2 · LLM", "orange", "S1 unsure → LLM chose among S1's top candidates."),
    Route.HUMAN: ("Human queue", "red", "S1 and the LLM were both unsure — deferred."),
}


# --------------------------------------------------------------------------- loading
@st.cache_resource(show_spinner="Loading models…")
def load_cascade(use_llm: bool):  # noqa: ANN201
    cfg = load_config(CONFIG_PATH, [f"paths.{k}={ROOT / v}" for k, v in _paths().items()])
    set_seed(cfg.seed)
    return (cfg, *build_cascade(cfg, use_llm=use_llm))


def _paths() -> dict[str, str]:
    raw = load_config(CONFIG_PATH).paths
    return {k: str(v) for k, v in raw.model_dump().items()}


def llm_status(cfg: Config) -> tuple[bool, str]:
    """Is the configured Ollama model reachable? (Only checked for the ollama provider.)"""
    if cfg.llm.provider != "ollama":
        return True, f"{cfg.llm.provider}: {cfg.llm.model}"
    try:
        tags = httpx.get(f"{cfg.llm.base_url}/api/tags", timeout=2).json()
    except (httpx.HTTPError, ValueError):
        return False, "Ollama is not running"
    names = {m["name"] for m in tags.get("models", [])}
    if cfg.llm.model not in names:
        return False, f"model {cfg.llm.model} not pulled"
    return True, f"Ollama: {cfg.llm.model}"


# --------------------------------------------------------------------------- predict tab
def render_decision(d: Decision, names: list[str], tau: float, temperature: float) -> None:
    title, color, why = ROUTE_STYLE[d.route]
    intent = names[d.label] if d.label is not None else "— deferred to a human —"
    st.markdown(f"### :{color}[{intent}]")
    c1, c2, c3 = st.columns(3)
    c1.metric("Decided by", title)
    c2.metric("S1 calibrated confidence", f"{d.s1_conf:.1%}", f"τ = {tau:.1%}", delta_color="off")
    c3.metric("Latency", f"{d.latency_ms:,.0f} ms")
    if d.defer_reason == "no_llm":
        why = "S1 was unsure and the LLM is disabled — deferred."
    st.caption(why + f"  (temperature T = {temperature:.2f})")

    left, right = st.columns([1, 1])
    with left:
        st.markdown("**S1 top candidates**")
        top = pd.DataFrame(
            {"intent": [names[i] for i in d.s1_topk], "probability": d.s1_topk_probs}
        )
        st.dataframe(
            top,
            hide_index=True,
            column_config={
                "probability": st.column_config.ProgressColumn(
                    format="%.3f", min_value=0.0, max_value=1.0
                )
            },
            use_container_width=True,
        )
    with right:
        if d.route == Route.S1:
            st.markdown("**LLM**: not called (S1 was confident).")
        else:
            st.markdown("**LLM**")
            if d.llm_valid is None:
                st.write("LLM disabled — escalated items go to the human queue.")
            else:
                llm = (
                    names[d.llm_label]
                    if d.llm_label is not None
                    else ("none_of_these" if d.llm_none else "invalid output")
                )
                st.write(f"Answer: `{llm}`")
                st.write(f"Trusted: {'yes' if d.llm_trusted else 'no'}")
                if d.llm_rationale:
                    st.write(f"Rationale: _{d.llm_rationale}_")
                st.write(f"LLM latency: {d.llm_latency_ms:,.0f} ms")
            if d.defer_reason:
                st.warning(f"Deferred to human: {d.defer_reason}")


def predict_tab() -> None:
    try:
        cfg0 = load_config(CONFIG_PATH)
    except Exception as exc:  # noqa: BLE001
        st.error(f"Could not load config: {exc}")
        return
    ok, status = llm_status(cfg0)
    use_llm = st.toggle("Use the LLM (System 2)", value=ok, disabled=not ok)
    st.caption(("🟢 " if ok else "🔴 ") + status)

    try:
        cfg, casc, labels, cal = load_cascade(use_llm)
    except FileNotFoundError as exc:
        st.error(f"{exc}\n\nTrain and calibrate first: `train-s1`, then `calibrate`.")
        return

    example = st.selectbox("Try an example", ["—", *EXAMPLES])
    text = st.text_area(
        "Customer message",
        value="" if example == "—" else example,
        placeholder="e.g. my card hasn't arrived yet",
    )
    if st.button("Classify", type="primary", disabled=not text.strip()):
        df = pd.DataFrame({"id": [f"app_{sha256_text(text)[:12]}"], "text": [text.strip()]})
        with st.spinner("Routing…"):
            d = casc.process(df, progress=False)[0]
        render_decision(d, labels.names, cal.tau, cal.temperature)


# --------------------------------------------------------------------------- dashboard tab
def _runs(kind: str) -> list[Path]:
    results = ROOT / "results"
    return sorted((p for p in results.glob(f"*_{kind}*") if p.is_dir()), reverse=True)


def _show_plots(run: Path) -> None:
    pngs = sorted((run / "plots").glob("*.png"))
    for i in range(0, len(pngs), 2):
        cols = st.columns(2)
        for col, png in zip(cols, pngs[i : i + 2], strict=False):
            col.image(str(png), caption=png.stem, use_container_width=True)


def dashboard_tab() -> None:
    static_runs, round_runs = _runs("run-static"), _runs("run-rounds")
    if not static_runs and not round_runs:
        st.info("No results yet. Run `run-static` and `run-rounds` to fill this tab.")
        return

    if static_runs:
        st.subheader("Static cascade vs baselines")
        run = st.selectbox("run-static folder", static_runs, format_func=lambda p: p.name)
        table = run / "main_table.csv"
        if table.exists():
            df = pd.read_csv(table, index_col=0)
            cols = [
                c
                for c in (
                    "accuracy_decided",
                    "accuracy_deferred_wrong",
                    "macro_f1_decided",
                    "s1_coverage",
                    "escalation_rate",
                    "deferral_rate",
                    "cost_per_1k_usd",
                    "latency_mean_ms",
                    "cost_saving_vs_B",
                )
                if c in df
            ]
            st.dataframe(df[cols].style.format(precision=3), use_container_width=True)
        metrics = run / "metrics.json"
        if metrics.exists():
            cal = json.loads(metrics.read_text()).get("calibration", {})
            if cal:
                c1, c2, c3 = st.columns(3)
                c1.metric("Temperature T", f"{cal['temperature']:.2f}")
                c2.metric("τ (calibrated)", f"{cal['tau']:.3f}")
                c3.metric(
                    "ECE (calib)",
                    f"{cal['ece_after']:.3f}",
                    f"{cal['ece_after'] - cal['ece_before']:+.3f}",
                    delta_color="inverse",
                )
        _show_plots(run)

    if round_runs:
        st.subheader("Learning loop")
        run = st.selectbox("run-rounds folder", round_runs, format_func=lambda p: p.name)
        rounds = run / "rounds.csv"
        if rounds.exists():
            st.dataframe(
                pd.read_csv(rounds).style.format(precision=3),
                hide_index=True,
                use_container_width=True,
            )
        _show_plots(run)


# --------------------------------------------------------------------------- main
def main() -> None:
    st.set_page_config(page_title="BANKING77 cascade", page_icon="🏦", layout="wide")
    st.title("Calibrated System 1 / System 2 cascade")
    st.caption(
        "DistilBERT answers when its calibrated confidence is high; otherwise an LLM picks "
        "from S1's top candidates; if the LLM is unsure the message goes to a human. "
        "Research prototype — not for real banking decisions."
    )
    predict, dashboard = st.tabs(["Classify a message", "Results dashboard"])
    with predict:
        predict_tab()
    with dashboard:
        dashboard_tab()


main()
