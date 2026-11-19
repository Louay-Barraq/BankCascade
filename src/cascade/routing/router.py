"""Route each item to S1 or the LLM based on calibrated confidence (FR-R1)."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

import numpy as np


class Route(StrEnum):
    """Where an item was decided."""

    S1 = "s1"
    LLM = "llm"
    HUMAN = "human"


@dataclass(frozen=True)
class Router:
    """Accept S1 iff ``max_prob ≥ tau`` and ``margin ≥ min_margin``; otherwise escalate."""

    tau: float
    min_margin: float = 0.0

    def accept(self, max_prob: np.ndarray, margin: np.ndarray) -> np.ndarray:
        """Boolean mask of items S1 keeps."""
        return (np.asarray(max_prob) >= self.tau) & (np.asarray(margin) >= self.min_margin)

    def decide(self, max_prob: float, margin: float) -> Route:
        """Route for a single item (LLM = escalate; S2 may later defer it to HUMAN)."""
        return Route.S1 if max_prob >= self.tau and margin >= self.min_margin else Route.LLM
