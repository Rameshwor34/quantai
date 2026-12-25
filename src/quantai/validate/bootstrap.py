"""Block bootstrap: confidence intervals for Sharpe and paired Sharpe gaps (H1)."""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

from quantai.validate.inputs import bootstrap_settings, finite_vector, paired_vectors


def sharpe_ratio(returns: np.ndarray, periods_per_year: float = 252.0) -> float:
    r = np.asarray(returns, dtype=float)
    r = r[np.isfinite(r)]
    if len(r) < 2:
        return float("nan")
    sd = r.std(ddof=1)
    if sd <= 1e-15:
        return 0.0
    return float(r.mean() / sd * np.sqrt(periods_per_year))


def default_block_len(n: int) -> int:
    return max(1, int(round(float(n) ** (1.0 / 3.0))))


def circular_block_indices(n: int, block_len: int, rng: np.random.Generator) -> np.ndarray:
    """One circular block bootstrap sample of length n (indices into 0..n-1)."""
    n = int(n)
    block_len = max(1, int(block_len))
    n_blocks = int(np.ceil(n / block_len))
    starts = rng.integers(0, n, size=n_blocks)
    offsets = np.arange(block_len)
    idx = (starts[:, None] + offsets[None, :]) % n
    return idx.reshape(-1)[:n]


def circular_block_index_matrix(n: int, block_len: int, n_boot: int, rng: np.random.Generator) -> np.ndarray:
    """(n_boot, n) matrix of circular block bootstrap indices."""
    n = int(n)
    block_len = max(1, int(block_len))
    n_blocks = int(np.ceil(n / block_len))
    starts = rng.integers(0, n, size=(int(n_boot), n_blocks))
    offsets = np.arange(block_len)
    idx = (starts[:, :, None] + offsets[None, None, :]) % n
    return idx.reshape(int(n_boot), n_blocks * block_len)[:, :n]


def stationary_block_indices(n: int, avg_block: int, rng: np.random.Generator) -> np.ndarray:
    """Politis-Romano stationary bootstrap (geometric block lengths, circular wrap)."""
    n = int(n)
    p = 1.0 / max(2.0, float(avg_block))
    idx = np.empty(n, dtype=int)
    idx[0] = int(rng.integers(0, n))
    for t in range(1, n):
        if rng.random() < p:
            idx[t] = int(rng.integers(0, n))
        else:
            idx[t] = (idx[t - 1] + 1) % n
    return idx


def _bootstrap_stats(
    values: np.ndarray,
    stat_fn,
    n_boot: int,
    block_len: int,
    seed: int,
) -> np.ndarray:
    rng = np.random.default_rng(seed)
    n = len(values)
    idx = circular_block_index_matrix(n, block_len, n_boot, rng)
    out = np.empty(n_boot)
    for b in range(n_boot):
        out[b] = stat_fn(values[idx[b]])
    return out


def block_bootstrap_ci(
    values: pd.Series | np.ndarray,
    stat_fn=None,
    *,
    n_boot: int = 1000,
    block_len: int | None = None,
    alpha: float = 0.05,
    seed: int = 42,
) -> dict:
    """Percentile block-bootstrap CI for a statistic of a 1D series (default: Sharpe)."""
    arr = finite_vector(values, 'values')
    n = len(arr)
    if stat_fn is None:
        stat_fn = lambda x: sharpe_ratio(x)  # noqa: E731
    if n < 5:
        return {"estimate": float("nan"), "ci_low": float("nan"), "ci_high": float("nan"), "n_boot": 0, "block_len": 0}
    bl = block_len if block_len is not None else default_block_len(n)
    bootstrap_settings(n, n_boot, bl, alpha)
    boots = _bootstrap_stats(arr, stat_fn, int(n_boot), bl, int(seed))
    boots = boots[np.isfinite(boots)]
    if len(boots) == 0:
        raise ValueError('bootstrap statistic is undefined for every draw')
    return {
        "estimate": float(stat_fn(arr)),
        "ci_low": float(np.quantile(boots, alpha / 2.0)),
        "ci_high": float(np.quantile(boots, 1.0 - alpha / 2.0)),
        "n_boot": int(len(boots)),
        "block_len": int(bl),
        "seed": int(seed),
    }


def paired_block_bootstrap_gap(
    returns_a: pd.Series | np.ndarray,
    returns_b: pd.Series | np.ndarray,
    *,
    n_boot: int = 2000,
    block_len: int | None = None,
    alpha: float = 0.05,
    periods_per_year: float = 252.0,
    seed: int = 42,
) -> dict:
    """Paired block bootstrap of Sharpe(A) - Sharpe(B) on the same time indices.

    Resamples time blocks jointly for both return series (preserves cross-correlation).
    Requires equal lengths, matching ordered Series indices and finite observations.
    Returns the observed gap, percentile CI and bootstrap tail fraction for gap <= 0.
    The legacy p_value field is that fraction, not a null-centered test p-value.
    """
    a, b = paired_vectors(returns_a, returns_b, ('returns_a', 'returns_b'))
    if not np.isfinite(periods_per_year) or periods_per_year <= 0:
        raise ValueError('periods_per_year must be positive and finite')
    n = len(a)
    if n < 5:
        nan = float("nan")
        return {"gap": nan, "ci_low": nan, "ci_high": nan, "p_value": nan, "prob_positive": nan, "n_boot": 0}
    bl = block_len if block_len is not None else default_block_len(n)
    bootstrap_settings(n, n_boot, bl, alpha)
    rng = np.random.default_rng(seed)
    idx = circular_block_index_matrix(n, bl, int(n_boot), rng)
    gaps = np.empty(int(n_boot))
    for i in range(int(n_boot)):
        ii = idx[i]
        gaps[i] = sharpe_ratio(a[ii], periods_per_year) - sharpe_ratio(b[ii], periods_per_year)
    gaps = gaps[np.isfinite(gaps)]
    gap_obs = sharpe_ratio(a, periods_per_year) - sharpe_ratio(b, periods_per_year)
    return {
        "gap": float(gap_obs),
        "ci_low": float(np.quantile(gaps, alpha / 2.0)),
        "ci_high": float(np.quantile(gaps, 1.0 - alpha / 2.0)),
        "p_value": float(np.mean(gaps <= 0.0)),
        "prob_positive": float(np.mean(gaps > 0.0)),
        "n_boot": int(len(gaps)),
        "block_len": int(bl),
        "seed": int(seed),
        "pairs": int(n),
    }


def mean_ci(values: list[float] | np.ndarray, alpha: float = 0.05) -> dict:
    """Student-t confidence interval for a mean across seeds (small-sample H3/H2 CIs)."""
    arr = np.asarray(values, dtype=float)
    arr = arr[np.isfinite(arr)]
    n = len(arr)
    if n == 0:
        return {"mean": float("nan"), "ci_low": float("nan"), "ci_high": float("nan"), "n": 0}
    mean = float(arr.mean())
    if n == 1:
        return {"mean": mean, "ci_low": float("nan"), "ci_high": float("nan"), "n": 1}
    se = float(arr.std(ddof=1) / np.sqrt(n))
    tcrit = float(stats.t.ppf(1.0 - alpha / 2.0, df=n - 1))
    return {"mean": mean, "ci_low": mean - tcrit * se, "ci_high": mean + tcrit * se, "n": int(n)}
