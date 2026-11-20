"""Disk cache for LLM calls (FR-L5). Every LLM call must go through it."""

from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any

from cascade.utils import sha256_text


class LLMCache:
    """One JSON file per request in ``artifacts/llm_cache/<sha256>.json``."""

    def __init__(self, cache_dir: Path) -> None:
        self.dir = Path(cache_dir)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.hits = 0
        self.misses = 0
        self._lock = threading.Lock()

    @staticmethod
    def key(
        model: str,
        messages: list[dict[str, str]],
        schema: dict[str, Any],
        temperature: float,
        seed: int | None,
        max_tokens: int,
        prompt_version: str,
    ) -> str:
        """sha256 over everything that can change the response."""
        return sha256_text(
            model,
            json.dumps(messages, sort_keys=True, ensure_ascii=False),
            json.dumps(schema, sort_keys=True),
            repr(float(temperature)),
            repr(seed),
            str(max_tokens),
            prompt_version,
        )

    def _path(self, key: str) -> Path:
        return self.dir / f"{key}.json"

    def get(self, key: str) -> dict[str, Any] | None:
        path = self._path(key)
        if not path.exists():
            with self._lock:
                self.misses += 1
            return None
        with self._lock:
            self.hits += 1
        return json.loads(path.read_text(encoding="utf-8"))

    def put(self, key: str, entry: dict[str, Any]) -> None:
        """Atomic write (tmp file + rename) so an interrupted run never leaves half a file."""
        tmp = self._path(key).with_suffix(f".{threading.get_ident()}.tmp")
        tmp.write_text(json.dumps(entry, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(self._path(key))
