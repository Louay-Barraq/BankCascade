"""Prompt builders for System 2 (LLM_PROMPT.md v1). Examples come from Train only."""

from __future__ import annotations

import random

from cascade.data.labels import LabelInfo
from cascade.llm.schema import NONE_LABEL
from cascade.utils import sha256_text

SYSTEM_PROMPT = """You are an intent classifier for a bank's customer-support system.
Your job is to choose the single intent that best matches the customer's message.
Rules:
- Choose ONLY from the candidate intents provided, or "none_of_these" if none fits.
- Read the whole message; customers may mention several things — pick the main request.
- Answer with JSON only, following the given schema. Keep the rationale to one sentence.
- Use "low" confidence if two candidates fit almost equally well."""

RETRY_MESSAGE = (
    "Your previous answer was not valid. Reply with JSON only, "
    "using one of the allowed labels exactly as written."
)

_FOOTER = 'Return JSON: {"label": ..., "confidence": "high|medium|low", "rationale": ...}'


def shuffle_candidates(candidate_ids: list[int], item_id: str, seed: int) -> list[int]:
    """Deterministic per-item shuffle, so the LLM isn't biased by S1's ranking."""
    rng = random.Random(int(sha256_text(str(seed), item_id)[:16], 16))
    out = list(candidate_ids)
    rng.shuffle(out)
    return out


def _escape(text: str) -> str:
    return text.replace('"""', "'''").strip()


def build_candidate_prompt(text: str, candidate_ids: list[int], labels: LabelInfo) -> str:
    """User message for candidate-restricted mode (descriptions + examples per candidate)."""
    lines = ["Customer message:", f'"""{_escape(text)}"""', "", "Candidate intents:"]
    for cid in candidate_ids:
        lines.append(f"- {labels.names[cid]}: {labels.descriptions[cid]}")
        examples = labels.examples[cid]
        if examples:
            lines.append("  Examples: " + " | ".join(f'"{_escape(e)}"' for e in examples))
    lines.append(f"- {NONE_LABEL}: none of the intents above matches the message.")
    lines += ["", _FOOTER]
    return "\n".join(lines)


def build_full_prompt(text: str, labels: LabelInfo) -> str:
    """User message for full-label mode: all labels with descriptions, no examples."""
    lines = ["Customer message:", f'"""{_escape(text)}"""', "", "Candidate intents:"]
    for name, desc in zip(labels.names, labels.descriptions, strict=True):
        lines.append(f"- {name}: {desc}")
    lines.append(f"- {NONE_LABEL}: none of the intents above matches the message.")
    lines += ["", _FOOTER]
    return "\n".join(lines)
