"""Shared fixtures: a tiny synthetic BANKING77-shaped dataset."""

import numpy as np
import pandas as pd
import pytest

N_LABELS = 77


@pytest.fixture
def toy_data() -> tuple[pd.DataFrame, pd.DataFrame]:
    rng = np.random.default_rng(0)
    per_class = 20
    labels = np.repeat(np.arange(N_LABELS), per_class)
    train = pd.DataFrame(
        {
            "id": [f"train_{i:05d}" for i in range(1, len(labels) + 1)],
            "text": [f"message about topic {lab} variant {rng.integers(1000)}" for lab in labels],
            "label": labels,
        }
    )
    test = pd.DataFrame(
        {
            "id": [f"test_{i:05d}" for i in range(1, 2 * N_LABELS + 1)],
            "text": [f"test message {i % N_LABELS}" for i in range(2 * N_LABELS)],
            "label": np.arange(2 * N_LABELS) % N_LABELS,
        }
    )
    return train, test
