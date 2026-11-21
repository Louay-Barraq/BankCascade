"""Fusion trust rule for escalated messages (D-018).

Instead of trusting the LLM blindly (self-confidence rule) or only when it repeats S1's answer
(agreement rule), combine both: the LLM's chosen label gets a bonus ``weight`` on top of S1's
calibrated probability for it, and the higher-scoring of {S1's top-1, LLM's label} wins.

    score(S1 top-1) = p_S1(top-1)            (+ weight if the LLM chose it too)
    score(LLM label) = p_S1(LLM label) + weight

The LLM therefore overrules S1 unless S1 is clearly more confident in its own answer than in
the LLM's (by more than ``weight``). If the LLM gives no usable label (invalid output or
``none_of_these``) the message keeps S1's label. Optionally, messages whose winning score is
below ``min_score`` go to the human queue — ``min_score`` is chosen on Calibration for a
deferral budget, never on Test.
"""

from __future__ import annotations


def fusion_decision(
    s1_label: int,
    s1_prob: float,
    llm_label: int | None,
    llm_label_s1_prob: float | None,
    weight: float,
    min_score: float | None = None,
) -> tuple[int | None, float]:
    """Return ``(label, score)``; ``label`` is None when the message should be deferred.

    ``s1_prob`` is S1's calibrated probability of its top-1 label; ``llm_label_s1_prob`` is S1's
    calibrated probability of the LLM's label (None when the LLM gave no usable label).
    """
    if llm_label is None or llm_label_s1_prob is None:
        label, score = s1_label, s1_prob
    elif llm_label == s1_label:
        label, score = s1_label, s1_prob + weight
    else:
        llm_score = llm_label_s1_prob + weight
        label, score = (llm_label, llm_score) if llm_score > s1_prob else (s1_label, s1_prob)
    if min_score is not None and score < min_score:
        return None, score
    return label, score
