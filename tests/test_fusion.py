"""Fusion trust rule (D-018)."""

from cascade.routing.fusion import fusion_decision


def test_llm_overrules_unless_s1_clearly_more_confident() -> None:
    # S1 top-1 = 3 at 0.40, LLM picks 7 which S1 gives 0.30: 0.30 + 0.5 > 0.40 → LLM wins
    assert fusion_decision(3, 0.40, 7, 0.30, weight=0.5) == (7, 0.8)
    # S1 very sure of 3 (0.90), LLM's 7 only 0.02: 0.52 < 0.90 → S1 keeps its label
    assert fusion_decision(3, 0.90, 7, 0.02, weight=0.5) == (3, 0.9)


def test_agreement_gets_the_bonus_and_no_answer_keeps_s1() -> None:
    label, score = fusion_decision(3, 0.40, 3, 0.40, weight=0.5)
    assert label == 3 and abs(score - 0.9) < 1e-9
    assert fusion_decision(3, 0.40, None, None, weight=0.5) == (3, 0.40)


def test_min_score_defers_low_scores() -> None:
    assert fusion_decision(3, 0.40, None, None, weight=0.5, min_score=0.7) == (None, 0.40)
    assert fusion_decision(3, 0.40, 7, 0.30, weight=0.5, min_score=0.7)[0] == 7
    # weight 0 = S1 unless S1 itself prefers the LLM's label (never, since it is top-1)
    assert fusion_decision(3, 0.40, 7, 0.30, weight=0.0)[0] == 3
