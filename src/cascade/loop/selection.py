"""Selection of LLM-labelled hard cases for retraining (FR-A3, TECHNICAL_SPEC §9.2).

Golden rule 4: ``gold_label`` is never read unless ``label_source == "gold"`` (Experiment G).
"""

from __future__ import annotations

import pandas as pd

GOLD_COLUMN = "gold_label"
_LLM_COLUMNS = [
    "id",
    "text",
    "route",
    "llm_valid",
    "llm_trusted",
    "llm_label",
    "s1_label",
    "s1_margin",
    "s1_conf",
]


def select_cases(
    rows: pd.DataFrame,
    min_margin_sel: float = 0.2,
    per_class_cap: int = 30,
    label_source: str = "llm",
) -> pd.DataFrame:
    """Return selected rows with a ``train_label`` column.

    Eligible: route == "llm", LLM valid and trusted, LLM label present.
    Informative: LLM label ≠ S1 label, or S1 margin < ``min_margin_sel``.
    At most ``per_class_cap`` per training label, lowest S1 confidence first.
    """
    if label_source not in ("llm", "gold"):
        raise ValueError(f"label_source must be 'llm' or 'gold', got {label_source!r}")
    columns = _LLM_COLUMNS + ([GOLD_COLUMN] if label_source == "gold" else [])
    view = rows.loc[:, columns].copy()  # gold column physically absent in llm mode

    eligible = (
        (view["route"] == "llm")
        & view["llm_valid"].fillna(0).astype(bool)
        & view["llm_trusted"].fillna(0).astype(bool)
        & view["llm_label"].notna()
    )
    view = view[eligible]
    llm_label = view["llm_label"].astype(int)
    informative = (llm_label != view["s1_label"]) | (view["s1_margin"] < min_margin_sel)
    view = view[informative].copy()

    view["train_label"] = (
        view[GOLD_COLUMN].astype(int) if label_source == "gold" else view["llm_label"].astype(int)
    )
    view = view.sort_values(["s1_conf", "id"], kind="stable")
    selected = view.groupby("train_label", group_keys=False).head(per_class_cap)
    return selected.reset_index(drop=True)
