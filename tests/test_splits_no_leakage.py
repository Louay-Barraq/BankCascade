"""Splits must be disjoint, stratified and reproducible (golden rule 1)."""

import pytest

from cascade.config import DataConfig
from cascade.data.splits import (
    LeakageError,
    assert_disjoint,
    load_splits,
    make_dev_split,
    make_splits,
    save_splits,
)


def test_splits_disjoint_and_sized(toy_data) -> None:
    train, test = toy_data
    s = make_splits(train, test, DataConfig(), seed=1)
    assert_disjoint(s.train["id"], s.calib["id"], s.stream["id"], s.test["id"])
    assert len(s.train) + len(s.calib) + len(s.stream) == len(train)
    assert abs(len(s.train) / len(train) - 0.60) < 0.01
    assert abs(len(s.calib) / len(train) - 0.15) < 0.02
    assert set(s.stream["chunk"]) == {1, 2, 3, 4}
    assert s.train["label"].nunique() == 77  # stratified


def test_low_resource_drops_not_moves(toy_data) -> None:
    train, test = toy_data
    full = make_splits(train, test, DataConfig(), seed=1)
    low = make_splits(train, test, DataConfig(initial_train_frac=0.5), seed=1)
    assert len(low.train) < len(full.train)
    assert set(low.train["id"]) <= set(full.train["id"])
    assert list(low.stream["id"]) == list(full.stream["id"])
    assert list(low.calib["id"]) == list(full.calib["id"])


def test_reproducible(toy_data) -> None:
    train, test = toy_data
    a = make_splits(train, test, DataConfig(), seed=3)
    b = make_splits(train, test, DataConfig(), seed=3)
    assert list(a.calib["id"]) == list(b.calib["id"])


def test_dev_split_comes_from_train(toy_data) -> None:
    train, test = toy_data
    s = make_splits(train, test, DataConfig(), seed=1)
    fit, dev = make_dev_split(s.train, 0.1, seed=1)
    assert set(dev["id"]) <= set(s.train["id"])
    assert_disjoint(fit["id"], dev["id"], s.calib["id"], s.test["id"])


def test_assert_disjoint_detects_overlap() -> None:
    with pytest.raises(LeakageError):
        assert_disjoint(["a", "b"], ["b", "c"])
    with pytest.raises(LeakageError):
        assert_disjoint(["a", "a"])


def test_save_load_roundtrip(toy_data, tmp_path) -> None:
    train, test = toy_data
    s = make_splits(train, test, DataConfig(), seed=1)
    save_splits(s, tmp_path, [f"l{i}" for i in range(77)])
    loaded = load_splits(tmp_path)
    assert list(loaded.stream["id"]) == list(s.stream["id"])
    assert (tmp_path / "class_distribution.csv").exists()
