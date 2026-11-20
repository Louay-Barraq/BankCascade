"""System 2 with a fake client: caching, retry, trust rule, routing of none_of_these."""

import json

from cascade.config import LLMConfig
from cascade.data.labels import LabelInfo
from cascade.llm.prompt import build_candidate_prompt, shuffle_candidates
from cascade.llm.schema import NONE_LABEL
from cascade.llm.system2 import System2

NAMES = [f"label_{i}" for i in range(10)]
LABELS = LabelInfo(NAMES, [n.replace("_", " ") for n in NAMES], [["ex a", "ex b"]] * 10)


class FakeClient:
    model = "fake"

    def __init__(self, replies: list[str]) -> None:
        self.replies = list(replies)
        self.calls = 0

    def chat_json(self, messages, schema, temperature, seed, max_tokens):
        self.calls += 1
        raw = self.replies.pop(0)
        return raw, {"latency_ms": 10.0, "prompt_tokens": 100, "completion_tokens": 20}


def _ans(label: str, conf: str = "high") -> str:
    return json.dumps({"label": label, "confidence": conf, "rationale": "because"})


def _s2(tmp_path, replies, **cfg) -> tuple[System2, FakeClient]:
    client = FakeClient(replies)
    return System2(LLMConfig(**cfg), client, LABELS, tmp_path, seed=0), client


def test_trusted_answer_and_cache(tmp_path) -> None:
    s2, client = _s2(tmp_path, [_ans("label_3")])
    r = s2.classify("x1", "hello", [3, 1, 2, 4, 5])
    assert r.label == 3 and r.trusted and r.valid and not r.none_of_these
    assert r.est_cost_usd > 0
    r2 = s2.classify("x1", "hello", [3, 1, 2, 4, 5])  # cached: no new call
    assert client.calls == 1 and r2.label == 3


def test_retry_then_valid(tmp_path) -> None:
    s2, client = _s2(tmp_path, ["garbage", _ans("label_1")])
    r = s2.classify("x2", "hi", [3, 1, 2, 4, 5])
    assert client.calls == 2 and r.label == 1 and r.trusted and r.n_calls == 2


def test_invalid_twice_is_untrusted(tmp_path) -> None:
    s2, _ = _s2(tmp_path, ["garbage", _ans("label_9")])  # label_9 not a candidate
    r = s2.classify("x3", "hi", [3, 1, 2, 4, 5])
    assert not r.valid and not r.trusted and r.label is None


def test_none_of_these_and_low_confidence_untrusted(tmp_path) -> None:
    s2, _ = _s2(tmp_path, [_ans(NONE_LABEL), _ans("label_2", "low")])
    r = s2.classify("x4", "a", [3, 1, 2, 4, 5])
    assert r.none_of_these and not r.trusted and r.label is None
    r = s2.classify("x5", "b", [3, 1, 2, 4, 5])
    assert r.label == 2 and not r.trusted


def test_self_consistency_majority(tmp_path) -> None:
    s2, _ = _s2(tmp_path, [_ans("label_1"), _ans("label_2"), _ans("label_1")], n_samples=3)
    r = s2.classify("x6", "c", [3, 1, 2, 4, 5])
    assert r.label == 1 and r.trusted and r.labels == [1, 2, 1]


def test_shuffle_deterministic_and_prompt_has_candidates() -> None:
    a = shuffle_candidates([1, 2, 3, 4, 5], "item", 0)
    assert a == shuffle_candidates([1, 2, 3, 4, 5], "item", 0)
    assert sorted(a) == [1, 2, 3, 4, 5]
    prompt = build_candidate_prompt("my card", a, LABELS)
    assert all(NAMES[c] in prompt for c in a) and NONE_LABEL in prompt
    assert "label_9" not in prompt


def test_identical_concurrent_requests_call_llm_once(tmp_path) -> None:
    import threading
    from concurrent.futures import ThreadPoolExecutor

    class SlowClient(FakeClient):
        def __init__(self) -> None:
            super().__init__([])
            self.lock = threading.Lock()

        def chat_json(self, messages, schema, temperature, seed, max_tokens):
            import time

            with self.lock:
                self.calls += 1
            time.sleep(0.05)
            return _ans("label_3"), {"latency_ms": 1.0, "prompt_tokens": 1, "completion_tokens": 1}

    client = SlowClient()
    s2 = System2(LLMConfig(shuffle_candidates=False), client, LABELS, tmp_path, seed=0)
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(
            pool.map(lambda _: s2.classify("same", "same text", [3, 1, 2, 4, 5]), range(8))
        )
    assert client.calls == 1
    assert all(r.label == 3 for r in results)
    assert not list(tmp_path.glob("*.tmp"))


def test_agreement_trust_rule(tmp_path) -> None:
    """agreement: trusted iff the LLM label equals S1's top-1 (topk[0]), whatever its confidence."""
    s2, _ = _s2(
        tmp_path,
        [_ans("label_3", "low"), _ans("label_1", "high"), _ans(NONE_LABEL)],
        trust_rule="agreement",
    )
    agree = s2.classify("a1", "m1", [3, 1, 2, 4, 5])
    assert agree.label == 3 and agree.trusted and agree.confidence == "low"
    disagree = s2.classify("a2", "m2", [3, 1, 2, 4, 5])
    assert disagree.label == 1 and not disagree.trusted
    none = s2.classify("a3", "m3", [3, 1, 2, 4, 5])
    assert none.none_of_these and not none.trusted


def test_trust_rule_does_not_change_cache_key(tmp_path) -> None:
    """Switching the trust rule reuses cached answers (it is applied after the call)."""
    s2, client = _s2(tmp_path, [_ans("label_1")])
    assert s2.classify("k1", "m", [3, 1, 2]).trusted
    s2b, client_b = _s2(tmp_path, [], trust_rule="agreement")
    assert not s2b.classify("k1", "m", [3, 1, 2]).trusted
    assert client.calls == 1 and client_b.calls == 0


def test_think_flag_cache_key_and_payload(monkeypatch) -> None:
    """think=None keeps old cache keys; think=False is a different key and reaches the payload."""
    from cascade.llm.cache import LLMCache
    from cascade.llm.client import OllamaClient

    args = ("m", [{"role": "user", "content": "x"}], {"type": "object"}, 0.0, 42, 150, "v2")
    assert LLMCache.key(*args) == LLMCache.key(*args, None)
    assert LLMCache.key(*args, False) != LLMCache.key(*args)

    sent: list[dict] = []

    def fake_post(self, path, payload, headers=None):
        sent.append(payload)
        return {"message": {"content": "{}"}, "prompt_eval_count": 1, "eval_count": 1}, 1.0

    monkeypatch.setattr(OllamaClient, "_post", fake_post)
    for think in (None, False):
        OllamaClient(LLMConfig(think=think)).chat_json(
            [{"role": "user", "content": "x"}], {}, 0.0, 1, 10
        )
    assert "think" not in sent[0] and sent[1]["think"] is False
