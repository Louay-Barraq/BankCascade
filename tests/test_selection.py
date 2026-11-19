"""Selection rule; gold labels must never be read in llm mode (golden rule 4)."""

import pandas as pd
import pytest

from cascade.loop.selection import select_cases


class GoldTrap(pd.DataFrame):
    """DataFrame that raises if the gold_label column is accessed in any way."""

    @property
    def _constructor(self):
        return GoldTrap

    def __getitem__(self, key):
        keys = key if isinstance(key, list) else [key] if isinstance(key, str) else []
        if "gold_label" in keys:
            raise AssertionError("gold_label read in llm mode!")
        return super().__getitem__(key)

    @property
    def loc(self):  # noqa: D401
        outer = super().loc

        class _Loc:
            def __getitem__(self, key):
                cols = key[1] if isinstance(key, tuple) else None
                if cols is not None and "gold_label" in (
                    cols if isinstance(cols, list) else [cols]
                ):
                    raise AssertionError("gold_label read via .loc in llm mode!")
                return outer[key]

        return _Loc()


def _rows() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "id": ["a", "b", "c", "d", "e", "f"],
            "text": list("abcdef"),
            "route": ["llm", "llm", "llm", "human", "llm", "llm"],
            "llm_valid": [1, 1, 1, 0, 1, 1],
            "llm_trusted": [1, 1, 0, 0, 1, 1],
            "llm_label": [5, 3, 5, None, 3, 7],
            "s1_label": [4, 3, 1, 2, 3, 7],
            "s1_margin": [0.5, 0.1, 0.5, 0.5, 0.9, 0.9],
            "s1_conf": [0.3, 0.4, 0.2, 0.1, 0.5, 0.6],
            "gold_label": [5, 9, 5, 2, 3, 7],
        }
    )


def test_eligibility_and_informativeness() -> None:
    sel = select_cases(_rows(), min_margin_sel=0.2, per_class_cap=30)
    # a: disagree → in; b: agree but low margin → in; c: untrusted; d: human;
    # e/f: agree with high margin → not informative
    assert sorted(sel["id"]) == ["a", "b"]
    assert dict(zip(sel["id"], sel["train_label"], strict=True)) == {"a": 5, "b": 3}
    assert "gold_label" not in sel.columns


def test_gold_never_read_in_llm_mode() -> None:
    sel = select_cases(GoldTrap(_rows()))
    assert len(sel) == 2


def test_gold_mode_uses_gold() -> None:
    sel = select_cases(_rows(), label_source="gold")
    assert dict(zip(sel["id"], sel["train_label"], strict=True)) == {"a": 5, "b": 9}


def test_per_class_cap_prefers_low_confidence() -> None:
    rows = pd.DataFrame(
        {
            "id": [f"x{i}" for i in range(5)],
            "text": ["t"] * 5,
            "route": ["llm"] * 5,
            "llm_valid": [1] * 5,
            "llm_trusted": [1] * 5,
            "llm_label": [1] * 5,
            "s1_label": [0] * 5,
            "s1_margin": [0.5] * 5,
            "s1_conf": [0.5, 0.1, 0.4, 0.2, 0.3],
        }
    )
    sel = select_cases(rows, per_class_cap=2)
    assert list(sel["id"]) == ["x1", "x3"]


def test_bad_label_source() -> None:
    with pytest.raises(ValueError):
        select_cases(_rows(), label_source="oracle")
