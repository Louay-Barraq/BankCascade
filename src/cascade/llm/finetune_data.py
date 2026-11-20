"""Training data for fine-tuning the System 2 LLM (QLoRA, D-016). Train split only.

Each record is one chat in the exact format System 2 sends at inference time
(``SYSTEM_PROMPT`` + ``build_candidate_prompt``), so the fine-tuned model sees no
train/serve mismatch. Candidates = the gold intent + the hardest other intents according
to S1's logits on that message (shuffled per item, like at inference). For a fraction
``finetune.none_rate`` of records the gold intent is left out and the target is
``none_of_these``, so the model keeps that option. Calibration and Test are never read.
"""

from __future__ import annotations

import json
import random
from pathlib import Path

import numpy as np
import pandas as pd

from cascade.data.labels import LabelInfo
from cascade.llm.prompt import SYSTEM_PROMPT, build_candidate_prompt, shuffle_candidates
from cascade.llm.schema import NONE_LABEL


def candidates_for(logits_row: np.ndarray, gold: int, k: int, include_gold: bool) -> list[int]:
    """Gold (if included) + the highest-scoring non-gold labels, ``k`` in total."""
    ranked = [int(c) for c in np.argsort(-logits_row, kind="stable") if int(c) != gold]
    return [gold, *ranked[: k - 1]] if include_gold else ranked[:k]


def target_json(label: str, labels: LabelInfo) -> str:
    """Assistant answer in the System 2 schema; rationale = the intent's description."""
    if label == NONE_LABEL:
        rationale = "None of the candidate intents matches the message."
    else:
        rationale = f"The customer {labels.descriptions[labels.label2id[label]]}."
    return json.dumps({"label": label, "confidence": "high", "rationale": rationale})


def build_records(
    df: pd.DataFrame,
    logits: np.ndarray,
    labels: LabelInfo,
    top_k: int,
    none_rate: float,
    seed: int,
) -> list[dict]:
    """One chat record per row of ``df`` (columns ``id``, ``text``, ``label``)."""
    if len(df) != len(logits):
        raise ValueError("df and logits must have the same length")
    rng = random.Random(seed)
    records = []
    for (_, row), lg in zip(df.iterrows(), logits, strict=True):
        gold = int(row["label"])
        include_gold = rng.random() >= none_rate
        cands = shuffle_candidates(candidates_for(lg, gold, top_k, include_gold), row["id"], seed)
        answer = labels.names[gold] if include_gold else NONE_LABEL
        records.append(
            {
                "id": row["id"],
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": build_candidate_prompt(row["text"], cands, labels)},
                    {"role": "assistant", "content": target_json(answer, labels)},
                ],
            }
        )
    return records


def write_jsonl(records: list[dict], path: Path) -> None:
    """Write records as JSON lines (UTF-8, LF)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
