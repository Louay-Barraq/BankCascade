"""System 2 output contract (LLM_PROMPT.md §1): per-request JSON schema + validation."""

from __future__ import annotations

import json
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

NONE_LABEL = "none_of_these"
RATIONALE_MAX_LEN = 300


class LLMAnswer(BaseModel):
    """A parsed LLM answer. ``label`` is checked against the candidates separately."""

    model_config = ConfigDict(extra="forbid")

    label: str
    confidence: Literal["high", "medium", "low"]
    rationale: str = Field(max_length=RATIONALE_MAX_LEN)


def build_json_schema(candidates: list[str]) -> dict[str, Any]:
    """JSON schema whose ``label`` enum is exactly the candidates + ``none_of_these``."""
    return {
        "type": "object",
        "properties": {
            "label": {"type": "string", "enum": [*candidates, NONE_LABEL]},
            "confidence": {"type": "string", "enum": ["high", "medium", "low"]},
            "rationale": {"type": "string", "maxLength": RATIONALE_MAX_LEN},
        },
        "required": ["label", "confidence", "rationale"],
        "additionalProperties": False,
    }


def parse_answer(raw: str, candidates: list[str]) -> LLMAnswer | None:
    """Parse + validate raw LLM text. Returns ``None`` if invalid in any way."""
    try:
        data = json.loads(raw)
        if isinstance(data, dict) and isinstance(data.get("rationale"), str):
            # Over-long rationales are harmless; truncate rather than reject.
            data["rationale"] = data["rationale"][:RATIONALE_MAX_LEN]
        answer = LLMAnswer.model_validate(data)
    except (json.JSONDecodeError, ValidationError, TypeError):
        return None
    if answer.label not in candidates and answer.label != NONE_LABEL:
        return None
    return answer
