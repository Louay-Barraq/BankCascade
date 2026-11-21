"""Probe analysis helpers: trust-rule columns and the cascade-level estimate."""

import pandas as pd
import pytest

from cascade.llm.probe import cascade_estimate, trust_columns


def _df() -> pd.DataFrame:
    # 4 escalated items: gold, S1 label, LLM label (None = no answer), LLM confidence
    return pd.DataFrame(
        {
            "gold": [1, 2, 3, 4],
            "s1_label": [1, 9, 3, 4],
            "cand_label": [1.0, 2.0, 7.0, None],
            "cand_confidence": ["high", "low", "medium", None],
        }
    )


def test_trust_columns() -> None:
    cols = trust_columns(_df())
    assert cols["self_confidence"].tolist() == [True, False, True, False]
    assert cols["agreement"].tolist() == [True, False, False, False]


def test_cascade_estimate_counts_deferred_as_not_correct() -> None:
    # 10 items in total: 6 accepted by S1 (5 right) + the 4 escalated above
    est = cascade_estimate(_df(), n_total=10, rest_correct=5)
    sc = est["self_confidence"]  # decides items 0 (right) and 2 (wrong)
    assert sc["coverage"] == pytest.approx(0.8)
    assert sc["accuracy_on_decided"] == pytest.approx(6 / 8)
    assert sc["correct_over_all"] == pytest.approx(0.6)
    ag = est["agreement"]  # decides item 0 only
    assert ag["coverage"] == pytest.approx(0.7)
    assert ag["accuracy_on_decided"] == pytest.approx(6 / 7)
    s1 = est["s1_only"]  # S1 right on items 0, 2, 3
    assert s1["coverage"] == 1.0 and s1["accuracy_on_decided"] == pytest.approx(0.8)


def test_fusion_estimate_and_budget_threshold() -> None:
    from cascade.llm.probe import fusion_estimate

    df = pd.DataFrame(
        {
            "gold": [1, 2, 3, 4],
            "s1_label": [1, 9, 3, 8],
            "s1_prob": [0.5, 0.6, 0.4, 0.3],
            "cand_label": [1.0, 2.0, 7.0, None],
            "s1_prob_llm": [0.5, 0.3, 0.1, None],
        }
    )
    # w = 0.5: item0 agree→1 ✓ (0.5+0.5); item1 0.3+0.5 > 0.6 → 2 ✓; item2 0.1+0.5 > 0.4 → 7 ✗;
    # item3 no LLM label → S1's 8 ✗. 10 items in total, 6 outside the probe (5 right).
    est = fusion_estimate(df, n_total=10, rest_correct=5, weight=0.5)
    assert est["coverage"] == 1.0 and est["accuracy_on_decided"] == pytest.approx(0.7)
    # budget 10 % of 10 items = 1 deferred: the lowest score (item3, 0.3) goes to the human
    est5 = fusion_estimate(df, n_total=10, rest_correct=5, weight=0.5, budget=0.1)
    assert est5["coverage"] == pytest.approx(0.9)
    assert est5["accuracy_on_decided"] == pytest.approx(7 / 9)
    assert est5["min_score"] == pytest.approx(0.6)  # next-lowest score = new threshold
