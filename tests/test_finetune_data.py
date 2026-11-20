"""Fine-tuning data: candidates, none_of_these share, target schema, prompt identical to S2."""

import json

import numpy as np
import pandas as pd

from cascade.data.labels import LabelInfo
from cascade.llm.finetune_data import build_records, candidates_for
from cascade.llm.prompt import build_candidate_prompt, shuffle_candidates
from cascade.llm.schema import NONE_LABEL, build_json_schema, parse_answer

NAMES = [f"label_{i}" for i in range(10)]
LABELS = LabelInfo(NAMES, [f"wants thing {i}" for i in range(10)], [[] for _ in range(10)])


def test_candidates_gold_plus_hardest_negatives() -> None:
    row = np.array([0.0, 5.0, 1.0, 4.0, 3.0, 2.0, 0, 0, 0, 0])
    assert candidates_for(row, gold=2, k=4, include_gold=True) == [2, 1, 3, 4]
    assert candidates_for(row, gold=1, k=3, include_gold=False) == [3, 4, 5]


def test_records_match_inference_prompt_and_schema() -> None:
    n = 400
    rng = np.random.default_rng(0)
    df = pd.DataFrame(
        {"id": [f"t{i}" for i in range(n)], "text": ["msg"] * n, "label": rng.integers(0, 10, n)}
    )
    logits = rng.normal(size=(n, 10))
    recs = build_records(df, logits, LABELS, top_k=5, none_rate=0.1, seed=42)
    n_none = 0
    for r, (_, row), lg in zip(recs, df.iterrows(), logits, strict=True):
        sys_msg, user, asst = r["messages"]
        ans = json.loads(asst["content"])
        names = [
            line[2:].split(":")[0]
            for line in user["content"].splitlines()
            if line.startswith("- ") and not line.startswith(f"- {NONE_LABEL}")
        ]
        assert len(names) == 5
        # the answer is valid under the per-request schema System 2 would use
        assert parse_answer(asst["content"], names) is not None
        assert build_json_schema(names)  # schema builds for these candidates
        if ans["label"] == NONE_LABEL:
            n_none += 1
            assert NAMES[row["label"]] not in names
        else:
            assert ans["label"] == NAMES[row["label"]]
            cands = shuffle_candidates(
                candidates_for(lg, int(row["label"]), 5, True), row["id"], 42
            )
            assert user["content"] == build_candidate_prompt("msg", cands, LABELS)
    assert 0.05 < n_none / n < 0.15
