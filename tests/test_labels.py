"""Label info: descriptions and Train-only examples."""

from cascade.data.labels import auto_description, build_label_info


def test_auto_description() -> None:
    assert auto_description("Refund_not_showing_up") == "refund not showing up"


def test_examples_only_from_given_split(toy_data) -> None:
    train, _ = toy_data
    names = [f"l{i}" for i in range(77)]
    info = build_label_info(names, train, examples_per_label=2, seed=0)
    assert all(len(e) == 2 for e in info.examples)
    train_texts = set(train["text"])
    assert all(t in train_texts for ex in info.examples for t in ex)
    assert info.label2id["l5"] == 5
