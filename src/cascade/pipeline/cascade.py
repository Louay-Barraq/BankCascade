"""The full cascade: S1 → temperature scaling → router → (LLM → trust rule) → decision.

See TECHNICAL_SPEC §1 and §7.3. Deferred (HUMAN) items get ``label=None``.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field

import numpy as np
import pandas as pd
from tqdm import tqdm

from cascade.llm.system2 import System2
from cascade.models.base import Classifier
from cascade.routing.fusion import fusion_decision
from cascade.routing.router import Route, Router
from cascade.uncertainty.features import compute_features
from cascade.utils import Timer


@dataclass
class Decision:
    """Outcome for one message (one row of ``predictions_*.parquet``)."""

    id: str
    text: str
    route: Route
    label: int | None
    s1_label: int
    s1_conf: float
    s1_margin: float
    s1_entropy: float
    s1_topk: list[int]
    s1_topk_probs: list[float] = field(default_factory=list)  # calibrated, same order
    llm_label: int | None = None
    llm_labels: list[int | None] = field(default_factory=list)
    llm_valid: bool | None = None
    llm_trusted: bool | None = None
    llm_none: bool | None = None
    llm_rationale: str | None = None
    llm_candidates: list[int] = field(default_factory=list)
    s1_latency_ms: float = 0.0
    llm_latency_ms: float = 0.0
    latency_ms: float = 0.0
    est_cost_usd: float = 0.0
    defer_reason: str | None = None


def defer_reason(valid: bool, none_of_these: bool, trusted: bool) -> str | None:
    """Why an escalated item goes to the human queue (None = LLM answer accepted)."""
    if not valid:
        return "invalid"
    if none_of_these:
        return "none_of_these"
    if not trusted:
        return "untrusted"
    return None


class Cascade:
    """Calibrated S1 with escalation to System 2 and a human fallback."""

    def __init__(
        self,
        s1: Classifier | None,
        temperature: float,
        router: Router,
        s2: System2 | None,
        top_k: int = 5,
        llm_mode: str | None = None,
        concurrency: int = 1,
    ) -> None:
        self.concurrency = max(1, concurrency)  # parallel LLM requests (llm.concurrency)
        self.llm_mode = llm_mode  # None → llm.mode from config; "full" for baseline B
        self.s1 = s1
        self.temperature = temperature
        self.router = router
        self.s2 = s2
        self.top_k = top_k

    def process(
        self,
        df: pd.DataFrame,
        logits: np.ndarray | None = None,
        escalate_mask: np.ndarray | None = None,
        progress: bool = True,
        s1_latency_ms: float | None = None,
    ) -> list[Decision]:
        """Route every row of ``df`` (columns ``id``, ``text``).

        ``logits``: precomputed S1 logits (skips S1 inference); pass the separately measured
        per-item CPU latency as ``s1_latency_ms`` in that case.
        ``escalate_mask``: force which items escalate (baseline C, random escalation).
        Without an S2, escalated items go straight to the human queue.
        """
        texts = df["text"].tolist()
        s1_ms_per_item = 0.0
        if logits is None:
            if self.s1 is None:
                raise ValueError("Need either an S1 model or precomputed logits")
            with Timer() as t:
                logits = self.s1.predict_logits(texts)
            s1_ms_per_item = t.elapsed_ms / max(1, len(texts))
        if s1_latency_ms is not None:
            s1_ms_per_item = s1_latency_ms
        feats = compute_features(logits, self.temperature, self.top_k)
        if escalate_mask is None:
            escalate = ~self.router.accept(feats.max_prob, feats.margin)
        else:
            escalate = np.asarray(escalate_mask, dtype=bool)

        decisions: list[Decision] = []
        rows = list(zip(df["id"], texts, strict=True))
        for i, (item_id, text) in enumerate(rows):
            d = Decision(
                id=item_id,
                text=text,
                route=Route.S1,
                label=int(feats.pred[i]),
                s1_label=int(feats.pred[i]),
                s1_conf=float(feats.max_prob[i]),
                s1_margin=float(feats.margin[i]),
                s1_entropy=float(feats.entropy[i]),
                s1_topk=[int(x) for x in feats.topk[i]],
                s1_topk_probs=[float(feats.probs[i, x]) for x in feats.topk[i]],
                s1_latency_ms=s1_ms_per_item,
            )
            decisions.append(d)

        # LLM calls are the bottleneck; run them concurrently when the server allows it
        # (Ollama: OLLAMA_NUM_PARALLEL). Order and results are unaffected: every call is
        # independent and goes through the cache.
        todo = [decisions[i] for i in np.flatnonzero(escalate)]
        bar = tqdm(total=len(todo), desc="cascade LLM", disable=not progress or not todo)
        if self.concurrency == 1 or self.s2 is None:
            for d in todo:
                self._escalate(d)
                bar.update()
        else:
            with ThreadPoolExecutor(max_workers=self.concurrency) as pool:
                for _ in pool.map(self._escalate, todo):
                    bar.update()
        bar.close()
        for d in decisions:
            d.latency_ms = d.s1_latency_ms + d.llm_latency_ms
        return decisions

    def _escalate(self, d: Decision) -> None:
        if self.s2 is None:
            d.route, d.label, d.defer_reason = Route.HUMAN, None, "no_llm"
            return
        r = self.s2.classify(d.id, d.text, d.s1_topk, mode=self.llm_mode)
        d.llm_label, d.llm_labels = r.label, r.labels
        d.llm_valid, d.llm_trusted, d.llm_none = r.valid, r.trusted, r.none_of_these
        d.llm_rationale, d.llm_candidates = r.rationale, r.candidates
        d.llm_latency_ms, d.est_cost_usd = r.latency_ms, r.est_cost_usd
        cfg = self.s2.cfg
        if cfg.trust_rule == "fusion":  # D-018: S1 probabilities arbitrate (see routing/fusion.py)
            probs = dict(zip(d.s1_topk, d.s1_topk_probs, strict=False))
            llm_p = probs.get(r.label) if r.label is not None else None
            label, _ = fusion_decision(
                d.s1_label,
                d.s1_conf,
                r.label if llm_p is not None else None,
                llm_p,
                cfg.fusion_weight,
                cfg.fusion_min_score,
            )
            d.defer_reason = None if label is not None else "low_fusion_score"
            d.route, d.label = (Route.LLM, label) if label is not None else (Route.HUMAN, None)
            return
        d.defer_reason = defer_reason(r.valid, r.none_of_these, r.trusted)
        if d.defer_reason is None:
            d.route, d.label = Route.LLM, r.label
        else:
            d.route, d.label = Route.HUMAN, None


def decisions_to_frame(decisions: list[Decision], gold: pd.Series | None = None) -> pd.DataFrame:
    """One row per decision; ``gold`` (aligned by position) is added for evaluation only."""
    frame = pd.DataFrame([asdict(d) for d in decisions])
    if not frame.empty:
        frame["route"] = frame["route"].map(lambda r: Route(r).value)
        frame["label"] = frame["label"].astype("Int64")
        frame["llm_label"] = frame["llm_label"].astype("Int64")
    if gold is not None:
        frame["gold"] = np.asarray(gold)
    return frame
