"""Disk cache for LLM calls (FR-L5). Every LLM call must go through it."""

from __future__ import annotations

import json
import threading
import time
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
        self._key_locks: dict[str, threading.Lock] = {}

    def lock_for(self, key: str) -> threading.Lock:
        """One lock per request key: identical concurrent requests run once, then hit the cache."""
        with self._lock:
            return self._key_locks.setdefault(key, threading.Lock())

    @staticmethod
    def key(
        model: str,
        messages: list[dict[str, str]],
        schema: dict[str, Any],
        temperature: float,
        seed: int | None,
        max_tokens: int,
        prompt_version: str,
        think: bool | None = None,
    ) -> str:
        """sha256 over everything that can change the response.

        ``think`` (thinking models) only enters the key when set, so keys of runs that never
        used it — every answer cached before the switch existed — are unchanged.
        """
        parts = [
            model,
            json.dumps(messages, sort_keys=True, ensure_ascii=False),
            json.dumps(schema, sort_keys=True),
            repr(float(temperature)),
            repr(seed),
            str(max_tokens),
            prompt_version,
        ]
        if think is not None:
            parts.append(f"think={think}")
        return sha256_text(*parts)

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
        target = self._path(key)
        tmp = target.with_suffix(f".{threading.get_ident()}.tmp")
        tmp.write_text(json.dumps(entry, ensure_ascii=False, indent=1), encoding="utf-8")
        for attempt in range(5):
            try:
                tmp.replace(target)
                return
            except PermissionError:
                # Windows refuses to replace a file another thread/process is replacing or
                # reading. The same key always maps to the same answer, so an existing target
                # is as good as ours.
                if target.exists():
                    tmp.unlink(missing_ok=True)
                    return
                time.sleep(0.05 * (attempt + 1))
        tmp.replace(target)
