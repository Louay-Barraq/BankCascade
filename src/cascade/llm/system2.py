"""System 2: cached LLM classification with validation, one retry and the trust rule.

See TECHNICAL_SPEC §8 and LLM_PROMPT.md §5–6.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from cascade.config import LLMConfig
from cascade.data.labels import LabelInfo
from cascade.llm.cache import LLMCache
from cascade.llm.client import LLMClient
from cascade.llm.prompt import (
    RETRY_MESSAGE,
    SYSTEM_PROMPT,
    build_candidate_prompt,
    build_full_prompt,
    shuffle_candidates,
)
from cascade.llm.schema import NONE_LABEL, LLMAnswer, build_json_schema, parse_answer


@dataclass
class SampleResult:
    """One LLM sample (after at most one retry)."""

    answer: LLMAnswer | None
    raw: str
    latency_ms: float
    prompt_tokens: int
    completion_tokens: int
    retried: bool
    cached: bool


@dataclass
class S2Result:
    """Outcome of System 2 for one item."""

    label: int | None  # majority label id; None if invalid or none_of_these
    labels: list[int | None]  # one per sample (None = invalid or none_of_these)
    valid: bool  # at least one valid sample
    trusted: bool
    none_of_these: bool
    rationale: str | None
    confidence: str | None  # self-reported confidence of the majority answer (high|medium|low)
    candidates: list[int]  # label ids shown to the LLM (in prompt order)
    latency_ms: float
    est_cost_usd: float
    n_calls: int
    samples: list[SampleResult] = field(default_factory=list, repr=False)


class System2:
    """Classify a message by asking the LLM to choose among candidate labels."""

    def __init__(
        self, cfg: LLMConfig, client: LLMClient, labels: LabelInfo, cache_dir: Path, seed: int
    ) -> None:
        self.cfg = cfg
        self.client = client
        self.labels = labels
        self.cache = LLMCache(cache_dir)
        self.seed = seed

    # ---------------------------------------------------------------- calls
    def _call(
        self, messages: list[dict[str, str]], schema: dict, temperature: float, seed: int
    ) -> tuple[str, dict, bool]:
        """One cached chat call → (raw, meta, cached)."""
        key = LLMCache.key(
            self.client.model,
            messages,
            schema,
            temperature,
            seed,
            self.cfg.max_tokens,
            self.cfg.prompt_version,
            self.cfg.think,
        )
        with self.cache.lock_for(key):  # identical concurrent requests: one call, then a hit
            hit = self.cache.get(key)
            if hit is not None:
                return hit["raw"], hit["meta"], True
            raw, meta = self.client.chat_json(
                messages, schema, temperature, seed, self.cfg.max_tokens
            )
            self._store(key, messages, temperature, seed, raw, meta)
        return raw, meta, False

    def _store(
        self,
        key: str,
        messages: list[dict[str, str]],
        temperature: float,
        seed: int,
        raw: str,
        meta: dict,
    ) -> None:
        self.cache.put(
            key,
            {
                "model": self.client.model,
                "messages": messages,
                "temperature": temperature,
                "seed": seed,
                "raw": raw,
                "meta": meta,
            },
        )

    def _sample(self, user: str, names: list[str], temperature: float, seed: int) -> SampleResult:
        schema = build_json_schema(names)
        messages = [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": user}]
        raw, meta, cached = self._call(messages, schema, temperature, seed)
        answer = parse_answer(raw, names)
        latency = meta["latency_ms"]
        p_tok, c_tok = meta["prompt_tokens"], meta["completion_tokens"]
        retried = False
        if answer is None:  # exactly one retry
            retried = True
            retry_messages = [
                *messages,
                {"role": "assistant", "content": raw},
                {"role": "user", "content": RETRY_MESSAGE},
            ]
            raw, meta2, cached2 = self._call(retry_messages, schema, temperature, seed)
            answer = parse_answer(raw, names)
            latency += meta2["latency_ms"]
            p_tok += meta2["prompt_tokens"]
            c_tok += meta2["completion_tokens"]
            cached = cached and cached2
        return SampleResult(answer, raw, latency, p_tok, c_tok, retried, cached)

    # ------------------------------------------------------------ public API
    def classify(
        self, item_id: str, text: str, topk: list[int] | None = None, mode: str | None = None
    ) -> S2Result:
        """Classify one message.

        ``mode="candidates"`` uses ``topk`` (S1's top-k label ids, shuffled per item);
        ``mode="full"`` shows all labels. Defaults to ``llm.mode``.
        With ``llm.trust_rule="agreement"`` an answer is trusted only if it equals S1's
        top-1 label, ``topk[0]`` (which is therefore required in both modes).
        """
        mode = mode or self.cfg.mode
        if mode == "candidates":
            if not topk:
                raise ValueError("candidate mode needs S1 top-k label ids")
            cands = list(topk[: self.cfg.top_k])
            if self.cfg.shuffle_candidates:
                cands = shuffle_candidates(cands, item_id, self.seed)
            user = build_candidate_prompt(text, cands, self.labels)
        else:
            cands = list(range(len(self.labels)))
            user = build_full_prompt(text, self.labels)
        names = [self.labels.names[c] for c in cands]

        n = self.cfg.n_samples
        temperature = self.cfg.temperature if n == 1 else self.cfg.sc_temperature
        samples = [self._sample(user, names, temperature, self.seed + i) for i in range(n)]
        result = self._aggregate(samples, cands)
        if self.cfg.trust_rule == "agreement":
            if not topk:
                raise ValueError("trust_rule='agreement' needs S1's top-k (topk[0] = S1 label)")
            result.trusted = result.label is not None and result.label == topk[0]
        return result

    def _aggregate(self, samples: list[SampleResult], cands: list[int]) -> S2Result:
        l2i = self.labels.label2id
        labels: list[int | None] = []
        for s in samples:
            ok = s.answer is not None and s.answer.label != NONE_LABEL
            labels.append(l2i[s.answer.label] if ok else None)  # type: ignore[union-attr]
        valid_answers = [s.answer for s in samples if s.answer is not None]
        valid = bool(valid_answers)

        votes = Counter(s.answer.label for s in samples if s.answer is not None)
        majority, count = votes.most_common(1)[0] if votes else (None, 0)
        none_of_these = majority == NONE_LABEL
        label = l2i[majority] if majority is not None and not none_of_these else None

        if len(samples) == 1:
            a = samples[0].answer
            trusted = a is not None and a.label != NONE_LABEL and a.confidence != "low"
        else:
            trusted = label is not None and count >= self.cfg.min_agreement

        rationale = next(
            (s.answer.rationale for s in samples if s.answer and s.answer.label == majority), None
        )
        confidence = next(
            (s.answer.confidence for s in samples if s.answer and s.answer.label == majority), None
        )
        p_tok = sum(s.prompt_tokens for s in samples)
        c_tok = sum(s.completion_tokens for s in samples)
        cost = (p_tok * self.cfg.price_per_1k_input + c_tok * self.cfg.price_per_1k_output) / 1000
        return S2Result(
            label=label,
            labels=labels,
            valid=valid,
            trusted=bool(trusted),
            none_of_these=none_of_these,
            rationale=rationale,
            confidence=confidence,
            candidates=cands,
            latency_ms=sum(s.latency_ms for s in samples),
            est_cost_usd=cost,
            n_calls=sum(1 + s.retried for s in samples),
            samples=samples,
        )
