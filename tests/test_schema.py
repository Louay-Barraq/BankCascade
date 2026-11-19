"""LLM output validation (golden rule 5)."""

import json

from cascade.llm.schema import NONE_LABEL, build_json_schema, parse_answer

CANDS = ["card_arrival", "card_delivery_estimate"]


def _raw(**kw) -> str:
    base = {"label": "card_arrival", "confidence": "high", "rationale": "x"}
    return json.dumps(base | kw)


def test_schema_enum_is_candidates_plus_none() -> None:
    schema = build_json_schema(CANDS)
    assert schema["properties"]["label"]["enum"] == [*CANDS, NONE_LABEL]
    assert schema["additionalProperties"] is False


def test_valid_answer() -> None:
    a = parse_answer(_raw(), CANDS)
    assert a is not None and a.label == "card_arrival"


def test_none_of_these_is_valid() -> None:
    a = parse_answer(_raw(label=NONE_LABEL), CANDS)
    assert a is not None and a.label == NONE_LABEL


def test_rejects_label_outside_candidates() -> None:
    assert parse_answer(_raw(label="lost_or_stolen_card"), CANDS) is None


def test_rejects_bad_json_and_bad_fields() -> None:
    assert parse_answer("not json", CANDS) is None
    assert parse_answer(_raw(confidence="very high"), CANDS) is None
    assert parse_answer(json.dumps({"label": "card_arrival"}), CANDS) is None
    assert parse_answer(_raw(extra=1), CANDS) is None
    assert parse_answer("[1, 2]", CANDS) is None


def test_long_rationale_truncated_not_rejected() -> None:
    a = parse_answer(_raw(rationale="y" * 1000), CANDS)
    assert a is not None and len(a.rationale) == 300
