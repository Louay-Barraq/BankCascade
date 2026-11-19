"""τ selection and sweeps."""

import numpy as np

from cascade.config import RoutingConfig
from cascade.routing.router import Route, Router
from cascade.routing.thresholds import (
    pick_tau,
    sweep_thresholds,
    tau_for_accuracy,
    tau_for_escalation,
)


def test_tau_for_escalation_hits_target() -> None:
    conf = np.linspace(0.01, 1.0, 100)
    tau = tau_for_escalation(conf, 0.25)
    assert np.mean(conf < tau) <= 0.25
    assert np.isclose(np.mean(conf < tau), 0.25)


def test_tau_for_accuracy() -> None:
    conf = np.array([0.9, 0.8, 0.7, 0.6])
    correct = np.array([True, True, False, False])
    assert tau_for_accuracy(conf, correct, 1.0) == 0.8
    assert tau_for_accuracy(conf, correct, 0.6) == 0.7
    assert tau_for_accuracy(conf, correct, 0.5) == 0.6
    unreachable = tau_for_accuracy(conf, np.zeros(4, bool), 0.9)
    assert unreachable > 0.9  # accepts nothing


def test_sweep_coverage_monotonic_and_selective_accuracy_on_toy() -> None:
    rng = np.random.default_rng(0)
    conf = rng.uniform(size=2000)
    correct = rng.uniform(size=2000) < conf  # accuracy grows with confidence
    sweep = sweep_thresholds(conf, correct, 11)
    assert (np.diff(sweep["coverage"]) <= 0).all()
    acc = sweep["selective_accuracy"].dropna().to_numpy()
    assert acc[-1] > acc[0]


def test_pick_tau_modes_and_router() -> None:
    conf = np.linspace(0.01, 1.0, 100)
    correct = conf > 0.5
    t1 = pick_tau(conf, correct, RoutingConfig(mode="target_escalation"))
    t2 = pick_tau(
        conf, correct, RoutingConfig(mode="target_accuracy", target_selective_accuracy=1.0)
    )
    assert t1 < t2 or np.isclose(t2, 0.51)
    r = Router(tau=0.5, min_margin=0.1)
    assert r.decide(0.9, 0.5) is Route.S1
    assert r.decide(0.9, 0.05) is Route.LLM
    assert r.decide(0.4, 0.5) is Route.LLM
    assert r.accept(np.array([0.9, 0.4]), np.array([0.5, 0.5])).tolist() == [True, False]
