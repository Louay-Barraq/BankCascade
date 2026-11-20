"""Shared helpers: seeding, run folders, timing, logging, hashing, device selection."""

from __future__ import annotations

import hashlib
import logging
import os
import random
import subprocess
import sys
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np
import yaml

if TYPE_CHECKING:
    from cascade.config import Config

_LOG_FORMAT = "%(asctime)s %(levelname)s %(name)s: %(message)s"


def get_logger(name: str = "cascade") -> logging.Logger:
    """Return a logger that prints to stderr once (idempotent)."""
    logger = logging.getLogger(name)
    if not logging.getLogger().handlers and not logger.handlers:
        handler = logging.StreamHandler(sys.stderr)
        handler.setFormatter(logging.Formatter(_LOG_FORMAT, datefmt="%H:%M:%S"))
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
        logger.propagate = False
    return logger


def use_utf8_console() -> None:
    """Make stdout/stderr UTF-8 (Windows consoles default to cp1252 and crash on τ, é, →)."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            reconfigure(encoding="utf-8", errors="replace")


def set_seed(seed: int) -> None:
    """Seed python, numpy and (if installed) torch for reproducibility."""
    random.seed(seed)
    np.random.seed(seed)
    os.environ["PYTHONHASHSEED"] = str(seed)
    try:
        import torch
    except ImportError:  # pragma: no cover - torch is a hard dependency in practice
        return
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


def get_device(preference: str = "auto") -> str:
    """Pick a torch device: cuda (desktop GTX) > mps (Apple) > cpu, unless forced."""
    if preference != "auto":
        return preference
    import torch

    if torch.cuda.is_available():
        return "cuda"
    if torch.backends.mps.is_available():
        return "mps"
    return "cpu"


def sha256_text(*parts: str) -> str:
    """Stable sha256 hex digest of the concatenated parts (separator-safe)."""
    h = hashlib.sha256()
    for part in parts:
        h.update(part.encode("utf-8"))
        h.update(b"\x1f")
    return h.hexdigest()


def git_hash() -> str:
    """Current git commit hash (with ``-dirty`` suffix), or ``unknown`` outside a repo."""
    try:
        commit = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], stderr=subprocess.DEVNULL, text=True
        ).strip()
        dirty = subprocess.check_output(
            ["git", "status", "--porcelain"], stderr=subprocess.DEVNULL, text=True
        ).strip()
        return f"{commit}-dirty" if dirty else commit
    except (subprocess.CalledProcessError, FileNotFoundError):
        return "unknown"


def new_run_id(run_name: str, command: str) -> str:
    """Run id like ``20261119-153012_default_run-static``."""
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    return f"{stamp}_{run_name}_{command}"


def create_run_dir(cfg: Config, command: str) -> Path:
    """Create ``results/<run_id>/`` with the resolved config and git hash; return its path."""
    run_dir = Path(cfg.paths.results_dir) / new_run_id(cfg.run_name, command)
    suffix = 1
    base = run_dir
    while run_dir.exists():
        run_dir = base.with_name(f"{base.name}_{suffix}")
        suffix += 1
    (run_dir / "plots").mkdir(parents=True)
    with (run_dir / "config.yaml").open("w", encoding="utf-8") as f:
        yaml.safe_dump(cfg.to_dict(), f, sort_keys=False)
    (run_dir / "git_hash.txt").write_text(git_hash() + "\n", encoding="utf-8")
    return run_dir


@dataclass
class Timer:
    """Accumulating wall-clock timer in milliseconds."""

    elapsed_ms: float = 0.0
    _start: float | None = field(default=None, repr=False)

    def __enter__(self) -> Timer:
        self._start = time.perf_counter()
        return self

    def __exit__(self, *exc: object) -> None:
        assert self._start is not None
        self.elapsed_ms += (time.perf_counter() - self._start) * 1000.0
        self._start = None


@contextmanager
def log_duration(label: str, logger: logging.Logger | None = None) -> Iterator[None]:
    """Log how long a block took."""
    log = logger or get_logger()
    with Timer() as t:
        yield
    log.info("%s took %.1f s", label, t.elapsed_ms / 1000.0)
