"""Provider-agnostic LLM clients (FR-L1): Ollama (default) and OpenAI-compatible APIs."""

from __future__ import annotations

import os
import time
from typing import Any, Protocol

import httpx

from cascade.config import LLMConfig
from cascade.utils import get_logger

log = get_logger(__name__)


class LLMClient(Protocol):
    """Returns ``(raw_text, meta)``; meta has latency_ms, prompt_tokens, completion_tokens."""

    model: str

    def chat_json(
        self,
        messages: list[dict[str, str]],
        schema: dict[str, Any],
        temperature: float,
        seed: int | None,
        max_tokens: int,
    ) -> tuple[str, dict[str, Any]]: ...


def _estimate_tokens(text: str) -> int:
    return max(1, len(text) // 4)


class _HTTPClient:
    def __init__(self, cfg: LLMConfig) -> None:
        self.cfg = cfg
        self.model = cfg.model
        self.http = httpx.Client(base_url=cfg.base_url, timeout=cfg.timeout_s)

    def _post(self, path: str, payload: dict[str, Any], headers: dict[str, str] | None = None):
        last_exc: Exception | None = None
        for attempt in range(self.cfg.network_retries + 1):
            try:
                start = time.perf_counter()
                resp = self.http.post(path, json=payload, headers=headers)
                resp.raise_for_status()
                return resp.json(), (time.perf_counter() - start) * 1000.0
            except (httpx.HTTPError, ValueError) as exc:
                last_exc = exc
                log.warning("LLM request failed (attempt %d): %s", attempt + 1, exc)
        raise RuntimeError(f"LLM request failed after retries: {last_exc}") from last_exc


class OllamaClient(_HTTPClient):
    """``POST /api/chat`` with ``format=<json schema>`` (constrained decoding)."""

    def chat_json(self, messages, schema, temperature, seed, max_tokens):
        options: dict[str, Any] = {
            "temperature": temperature,
            "num_predict": max_tokens,
            "num_ctx": self.cfg.num_ctx,
        }
        if seed is not None:
            options["seed"] = seed
        payload = {
            "model": self.model,
            "messages": messages,
            "format": schema,
            "stream": False,
            "options": options,
            "keep_alive": self.cfg.keep_alive,
        }
        if self.cfg.think is not None:  # thinking models (e.g. Qwen3.5): false = answer directly
            payload["think"] = self.cfg.think
        data, latency = self._post("/api/chat", payload)
        raw = data.get("message", {}).get("content", "")
        prompt_text = " ".join(m["content"] for m in messages)
        meta = {
            "latency_ms": latency,
            "prompt_tokens": data.get("prompt_eval_count") or _estimate_tokens(prompt_text),
            "completion_tokens": data.get("eval_count") or _estimate_tokens(raw),
            "tokens_estimated": "prompt_eval_count" not in data,
        }
        return raw, meta

    def unload(self) -> None:
        """Free the model's GPU memory now (it reloads on the next request).

        Needed on small GPUs (6 GB) so DistilBERT can be retrained between LLM phases.
        """
        try:
            self.http.post("/api/generate", json={"model": self.model, "keep_alive": 0})
        except httpx.HTTPError as exc:
            log.warning("Could not unload %s: %s", self.model, exc)


class OpenAICompatClient(_HTTPClient):
    """``POST /v1/chat/completions`` with a JSON-schema ``response_format``."""

    def chat_json(self, messages, schema, temperature, seed, max_tokens):
        key = os.environ.get(self.cfg.api_key_env, "")
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "response_format": {
                "type": "json_schema",
                "json_schema": {"name": "intent", "schema": schema, "strict": True},
            },
        }
        if seed is not None:
            payload["seed"] = seed
        data, latency = self._post(
            "/v1/chat/completions", payload, headers={"Authorization": f"Bearer {key}"}
        )
        raw = data["choices"][0]["message"].get("content") or ""
        usage = data.get("usage") or {}
        prompt_text = " ".join(m["content"] for m in messages)
        meta = {
            "latency_ms": latency,
            "prompt_tokens": usage.get("prompt_tokens") or _estimate_tokens(prompt_text),
            "completion_tokens": usage.get("completion_tokens") or _estimate_tokens(raw),
            "tokens_estimated": not usage,
        }
        return raw, meta


def make_client(cfg: LLMConfig) -> LLMClient:
    """Instantiate the client named by ``llm.provider``."""
    if cfg.provider == "ollama":
        return OllamaClient(cfg)
    return OpenAICompatClient(cfg)
