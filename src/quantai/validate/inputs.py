"""Shared input invariants for time-ordered statistical tests.

Array inputs are positional. Pandas inputs additionally carry observation labels.
Missing or non-finite periods must be resolved explicitly upstream, not silently
removed or converted into zero returns inside a test.
"""

from __future__ import annotations

from numbers import Integral

import numpy as np
import pandas as pd


def validate_index(index: pd.Index, name: str) -> None:
    if isinstance(index, pd.MultiIndex):
        raise ValueError(f"{name} requires a one-dimensional time index")
    if index.hasnans or not index.is_unique or not index.is_monotonic_increasing:
        raise ValueError(f"{name} index must be non-missing, unique and increasing")


def finite_vector(values: pd.Series | np.ndarray, name: str) -> np.ndarray:
    if isinstance(values, pd.Series):
        validate_index(values.index, name)
    arr = np.asarray(values, dtype=float)
    if arr.ndim != 1:
        raise ValueError(f"{name} must be a one-dimensional series")
    if not np.isfinite(arr).all():
        raise ValueError(f"{name} contains non-finite observations; resolve them upstream")
    return arr


def paired_vectors(a, b, names: tuple[str, str]) -> tuple[np.ndarray, np.ndarray]:
    x, y = finite_vector(a, names[0]), finite_vector(b, names[1])
    if len(x) != len(y):
        raise ValueError("paired series must have equal lengths")
    if isinstance(a, pd.Series) and isinstance(b, pd.Series) and not a.index.equals(b.index):
        raise ValueError("paired series must have identical ordered observation indices")
    return x, y


def finite_matrix(values, name: str) -> tuple[np.ndarray, list[str]]:
    if isinstance(values, pd.DataFrame):
        validate_index(values.index, name)
        labels = [str(c) for c in values.columns]
        arr = values.to_numpy(dtype=float)
    else:
        arr = np.asarray(values, dtype=float)
        if arr.ndim == 1:
            arr = arr[:, None]
        labels = [f"strategy_{i}" for i in range(arr.shape[1])] if arr.ndim == 2 else []
    if arr.ndim != 2 or not arr.shape[1]:
        raise ValueError(f"{name} must contain at least one strategy column")
    if len(set(labels)) != len(labels):
        raise ValueError(f"{name} column names must be unique")
    if not np.isfinite(arr).all():
        raise ValueError(f"{name} contains non-finite observations; resolve them upstream")
    return arr, labels


def bootstrap_settings(n: int, n_boot: int, block_len: int, alpha: float = 0.05) -> None:
    if isinstance(n_boot, bool) or not isinstance(n_boot, Integral) or n_boot <= 0:
        raise ValueError("n_boot must be a positive integer")
    if (
        isinstance(block_len, bool)
        or not isinstance(block_len, Integral)
        or not 1 <= block_len <= n
    ):
        raise ValueError("block_len must be an integer between 1 and the sample size")
    if not np.isfinite(alpha) or not 0 < alpha < 1:
        raise ValueError("alpha must be strictly between 0 and 1")
