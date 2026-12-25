"""Exploratory robustness diagnostics, separate from registered hypothesis gates.

All block operations resample paired observations, not independent strategy paths.
These summaries must not be used after looking at results to select a favourable
block size, margin or hypothesis family. They are not investment recommendations.
"""
from __future__ import annotations

from numbers import Integral

import numpy as np
import pandas as pd
from scipy.stats import beta

from quantai.validate.bootstrap import paired_block_bootstrap_gap, sharpe_ratio
from quantai.validate.inputs import bootstrap_settings, finite_vector, paired_vectors


def paired_block_sensitivity(
    a: pd.Series | np.ndarray,
    b: pd.Series | np.ndarray,
    block_lengths: list[int],
    *,
    n_boot: int = 1000,
    alpha: float = 0.05,
    periods_per_year: float = 252.0,
    seed: int = 42,
) -> dict:
    """Same calendar and statistic, every specified block length reported.

    Percentile interval envelope is descriptive, not a simultaneous CI.
    """
    x, _ = paired_vectors(a, b, ("a", "b"))
    if len(x) < 5 or not block_lengths or len(set(block_lengths)) != len(block_lengths):
        raise ValueError("need >=5 pairs and unique specified block lengths")
    for length in block_lengths:
        bootstrap_settings(len(x), n_boot, length, alpha)
    rows = [
        paired_block_bootstrap_gap(
            a, b, block_len=length, n_boot=n_boot, alpha=alpha,
            periods_per_year=periods_per_year, seed=seed,
        )
        for length in sorted(block_lengths)
    ]
    lower = min(row["ci_low"] for row in rows)
    upper = max(row["ci_high"] for row in rows)
    return {
        "exploratory": True, "pair_count": len(x), "alpha": alpha,
        "rows": rows, "interval_envelope": [lower, upper],
        "all_positive_intervals": lower > 0,
        "all_negative_intervals": upper < 0,
    }


def practical_equivalence(
    a: pd.Series | np.ndarray,
    b: pd.Series | np.ndarray,
    *,
    margin: float,
    block_lengths: list[int],
    n_boot: int = 1000,
    alpha: float = 0.05,
    periods_per_year: float = 252.0,
    seed: int = 42,
) -> dict:
    """Exploratory interval-based equivalence assessment at a supplied Sharpe margin.

    Uses central 1-2*alpha paired percentile intervals. Interval containment is
    an equivalence diagnostic (not an exact finite-sample TOST guarantee).
    """
    if not np.isfinite(margin) or margin <= 0 or not 0 < alpha < 0.5:
        raise ValueError("positive margin and 0 < alpha < 0.5 required")
    sensitivity = paired_block_sensitivity(
        a, b, block_lengths, n_boot=n_boot, alpha=2*alpha,
        periods_per_year=periods_per_year, seed=seed,
    )
    low, high = sensitivity["interval_envelope"]
    if low > -margin and high < margin:
        status = "inside_margin_all_lengths"
    elif low > margin:
        status = "above_margin_all_lengths"
    elif high < -margin:
        status = "below_margin_all_lengths"
    else:
        status = "inconclusive"
    return {**sensitivity, "margin": float(margin), "status": status}


def holm_adjust(p_values: pd.Series | np.ndarray) -> pd.Series | np.ndarray:
    """Holm step-down adjusted p-values, controlling FWER without independence."""
    p = finite_vector(p_values, "p_values")
    if not len(p) or ((p < 0) | (p > 1)).any():
        raise ValueError("p-values must be a nonempty vector in [0, 1]")
    order = np.argsort(p, kind="stable")
    adjusted = np.empty(len(p))
    adjusted[order] = np.minimum(1.0, np.maximum.accumulate((len(p)-np.arange(len(p)))*p[order]))
    if isinstance(p_values, pd.Series):
        return pd.Series(adjusted, index=p_values.index, name="holm_adjusted")
    return adjusted


def monte_carlo_tail_interval(exceedances: int, n_draws: int, *, confidence: float = 0.95) -> dict:
    """Exact Clopper-Pearson interval for independent Monte Carlo tail indicators.

    plus_one is a finite-resample tail estimate, not a universal valid p-value.
    The interval measures simulation error conditional on the resampling scheme.
    """
    if any(isinstance(v, bool) or not isinstance(v, Integral) for v in (exceedances, n_draws)):
        raise ValueError("counts must be integers")
    if not 0 <= exceedances <= n_draws or n_draws < 1 or not 0 < confidence < 1:
        raise ValueError("invalid Monte Carlo counts or confidence")
    tail = (1-confidence)/2
    low = 0.0 if exceedances == 0 else float(beta.ppf(tail, exceedances, n_draws-exceedances+1))
    high = 1.0 if exceedances == n_draws else float(beta.ppf(1-tail, exceedances+1, n_draws-exceedances))
    return {
        "count": int(exceedances), "draws": int(n_draws),
        "fraction": exceedances/n_draws, "plus_one": (exceedances+1)/(n_draws+1),
        "ci_low": low, "ci_high": high, "confidence": confidence,
    }


def contiguous_block_influence(
    a: pd.Series | np.ndarray, b: pd.Series | np.ndarray, *,
    block_len: int, periods_per_year: float = 252.0,
) -> dict:
    """Leave out each non-overlapping chronological block; report all Sharpe gaps.

    The range is a concentration diagnostic, not a sampling confidence interval.
    The last block may be shorter. Deletion is paired and deterministic.
    """
    x, y = paired_vectors(a, b, ("a", "b"))
    n = len(x)
    if isinstance(block_len, bool) or not isinstance(block_len, Integral) or not 1 <= block_len <= n-2:
        raise ValueError("block length must leave at least two observations")
    if not np.isfinite(periods_per_year) or periods_per_year <= 0:
        raise ValueError("invalid annualization")
    estimate = sharpe_ratio(x, periods_per_year)-sharpe_ratio(y, periods_per_year)
    rows = []
    for start in range(0, n, block_len):
        end = min(start+block_len, n)
        mask = np.ones(n, dtype=bool)
        mask[start:end] = False
        gap = sharpe_ratio(x[mask], periods_per_year)-sharpe_ratio(y[mask], periods_per_year)
        row = {"start_position": start, "end_exclusive": end, "gap": float(gap)}
        if isinstance(a, pd.Series):
            row.update(start_label=str(a.index[start]), last_label=str(a.index[end-1]))
        rows.append(row)
    gaps = [row["gap"] for row in rows]
    return {
        "exploratory": True, "estimate": float(estimate), "rows": rows,
        "range": [min(gaps), max(gaps)], "largest_absolute_change": max(abs(v-estimate) for v in gaps),
        "sign_flip": bool((estimate > 0 and min(gaps) < 0) or (estimate < 0 and max(gaps) > 0)),
    }
