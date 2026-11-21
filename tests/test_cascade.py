"""Cascade routing, deferral handling and cascade metrics (deferred ≠ correct)."""

import json

import numpy as np
import pandas as pd

from cascade.config import LLMConfig
from cascade.data.labels import LabelInfo
from cascade.eval.metrics import cascade_metrics
from cascade.llm.schema import NONE_LABEL
from cascade.llm.system2 import System2
from cascade.loop.buffer import Buffer
from cascade.pipeline.cascade import Cascade, decisions_to_frame
from cascade.routing.router import Route, Router

NAMES = [f"label_{i}" for i in range(6)]
LABELS = LabelInfo(NAMES, NAMES, [["e"]] * 6)


class ScriptedClient:
    """Answers based on a keyword in the message."""

    model = "scripted"

    def chat_json(self, messages, schema, temperature, seed, max_tokens):
        user = messages[1]["content"]
        if "defer" in user:
            label = NONE_LABEL
        else:
            label = schema["properties"]["label"]["enum"][0]
            label = "label_2" if "label_2" in schema["properties"]["label"]["enum"] else label
        raw = json.dumps({"label": label, "confidence": "high", "rationale": "r"})
        return raw, {"latency_ms": 100.0, "prompt_tokens": 50, "completion_tokens": 10}


def _setup(tmp_path):
    df = pd.DataFrame({"id": ["a", "b", "c"], "text": ["easy", "hard", "defer me"]})
    logits = np.full((3, 6), 0.0)
    logits[0, 0] = 10.0  # confident → S1
    logits[1, [1, 2]] = [1.0, 0.9]  # unsure → LLM
    logits[2, [3, 4]] = [1.0, 0.9]  # unsure → LLM says none → HUMAN
    s2 = System2(LLMConfig(top_k=3), ScriptedClient(), LABELS, tmp_path / "cache", seed=0)
    return df, logits, Cascade(None, 1.0, Router(tau=0.9), s2, top_k=3)


def test_routes_and_metrics(tmp_path) -> None:
    df, logits, casc = _setup(tmp_path)
    decisions = casc.process(df, logits=logits, progress=False)
    assert [d.route for d in decisions] == [Route.S1, Route.LLM, Route.HUMAN]
    assert decisions[1].label == 2 and decisions[2].label is None
    assert decisions[2].defer_reason == "none_of_these"

    frame = decisions_to_frame(decisions, gold=pd.Series([0, 2, 3]))
    m = cascade_metrics(frame, n_labels=6)
    assert m["accuracy_decided"] == 1.0
    assert np.isclose(m["accuracy_deferred_wrong"], 2 / 3)  # deferred never counted correct
    assert m["accuracy_oracle_human"] == 1.0
    assert np.isclose(m["escalation_rate"], 2 / 3)
    assert np.isclose(m["deferral_rate"], 1 / 3)
    assert m["cost_per_1k_usd"] > 0


def test_forced_escalation_and_no_llm(tmp_path) -> None:
    df, logits, casc = _setup(tmp_path)
    d = casc.process(
        df, logits=logits, escalate_mask=np.array([True, False, False]), progress=False
    )
    assert d[0].route == Route.LLM and d[1].route == Route.S1
    no_llm = Cascade(None, 1.0, Router(tau=0.9), None)
    d = no_llm.process(df, logits=logits, progress=False)
    assert d[1].route == Route.HUMAN and d[1].defer_reason == "no_llm"


def test_buffer_roundtrip(tmp_path) -> None:
    df, logits, casc = _setup(tmp_path)
    decisions = casc.process(df, logits=logits, progress=False)
    buf = Buffer(tmp_path / "buffer.sqlite")
    assert buf.add(decisions, round_=1, run_id="r", gold={"a": 0, "b": 2, "c": 3}) == 2
    esc = buf.escalations("r", 1)
    assert set(esc["id"]) == {"b", "c"}
    assert esc.loc[esc["id"] == "b", "s1_topk"].iloc[0][:2] == [1, 2]
    assert list(buf.human_queue("r")["reason"]) == ["none_of_these"]
    buf.mark_selected(["b"], "r")
    assert buf.escalations("r")["selected"].sum() == 1
    buf.close()


def test_parallel_escalation_matches_sequential(tmp_path) -> None:
    df = pd.DataFrame({"id": [f"m{i}" for i in range(12)], "text": ["unsure"] * 6 + ["defer"] * 6})
    logits = np.zeros((12, 6))
    logits[:, [1, 2, 3]] = [1.0, 0.9, 0.8]  # all unsure → all escalate

    def run(conc: int, cache: str) -> list:
        s2 = System2(LLMConfig(top_k=3), ScriptedClient(), LABELS, tmp_path / cache, seed=0)
        casc = Cascade(None, 1.0, Router(tau=0.99), s2, top_k=3, concurrency=conc)
        return [
            (d.id, d.route, d.label, d.defer_reason)
            for d in casc.process(df, logits=logits, progress=False)
        ]

    assert run(1, "a") == run(4, "b")


def test_fusion_rule_keeps_s1_label_when_llm_has_none_and_overrules_otherwise(tmp_path) -> None:
    """D-018: item b → LLM's label_2 wins (0.9+0.5·prob gap); item c → none_of_these → S1 label."""
    df, logits, _ = _setup(tmp_path)
    s2 = System2(
        LLMConfig(top_k=3, trust_rule="fusion", fusion_weight=0.5),
        ScriptedClient(),
        LABELS,
        tmp_path / "cache",
        seed=0,
    )
    decisions = Cascade(None, 1.0, Router(tau=0.9), s2, top_k=3).process(
        df, logits=logits, progress=False
    )
    assert [d.route for d in decisions] == [Route.S1, Route.LLM, Route.LLM]
    assert decisions[1].label == 2  # LLM overrules S1's top-1 (label 1)
    assert decisions[2].label == 3 and decisions[2].defer_reason is None  # S1 keeps its label

    s2_strict = System2(
        LLMConfig(top_k=3, trust_rule="fusion", fusion_weight=0.5, fusion_min_score=0.9),
        ScriptedClient(),
        LABELS,
        tmp_path / "cache",
        seed=0,
    )
    strict = Cascade(None, 1.0, Router(tau=0.9), s2_strict, top_k=3).process(
        df, logits=logits, progress=False
    )
    assert strict[2].route == Route.HUMAN and strict[2].defer_reason == "low_fusion_score"
