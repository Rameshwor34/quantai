"""Explicit observation, asset and scalar contracts for portfolio analytics."""
from __future__ import annotations

from numbers import Integral

import numpy as np
import pandas as pd

from quantai.validate.inputs import validate_index


def finite_returns(returns, *, min_rows: int = 1) -> pd.DataFrame:
    x = returns.copy() if isinstance(returns, pd.DataFrame) else pd.DataFrame(returns)
    validate_index(x.index, "returns")
    if len(x) < min_rows or not len(x.columns):
        raise ValueError(f"returns require at least {min_rows} rows and one asset")
    if not x.columns.is_unique or len(set(map(str, x.columns))) != len(x.columns):
        raise ValueError("asset identifiers must be unique, including their string labels")
    try:
        x = x.astype(float)
    except (TypeError, ValueError) as exc:
        raise ValueError("returns must contain numeric observations") from exc
    if not np.isfinite(x.to_numpy()).all():
        raise ValueError("returns contain non-finite observations; resolve missing periods upstream")
    return x


def aligned_weights(weights: pd.Series, assets: pd.Index) -> np.ndarray:
    if not isinstance(weights, pd.Series) or not weights.index.is_unique:
        raise ValueError("weights must be a uniquely labelled Series")
    if len(weights) != len(assets) or not assets.isin(weights.index).all():
        raise ValueError("weights must match the complete asset universe exactly")
    w = weights.reindex(assets).to_numpy(dtype=float)
    if not np.isfinite(w).all() or not np.isclose(w.sum(), 1.0, atol=1e-8, rtol=0):
        raise ValueError("weights must be finite and sum to one")
    return w


def positive_integer(value, name: str, *, minimum: int = 1) -> int:
    if isinstance(value, bool) or not isinstance(value, Integral) or value < minimum:
        raise ValueError(f"{name} must be an integer >= {minimum}")
    return int(value)


def positive_finite(value: float, name: str) -> float:
    if not np.isfinite(value) or value <= 0:
        raise ValueError(f"{name} must be positive and finite")
    return float(value)


def confidence(alpha: float) -> None:
    if not np.isfinite(alpha) or not 0 < alpha < 1:
        raise ValueError("alpha must be in (0, 1)")


def utc_timestamp(value, name: str) -> pd.Timestamp:
    """An explicit UTC timestamp; never infer a timezone from a date label."""
    try:
        stamp = pd.Timestamp(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{name} must be an explicit UTC timestamp") from exc
    if pd.isna(stamp) or stamp.tz is None or str(stamp.tz) != "UTC":
        raise ValueError(f"{name} must be an explicit UTC timestamp")
    return stamp


def admitted_prior_returns(
    training: pd.DataFrame, *, decision_at, expected_return_labels: pd.DatetimeIndex,
    return_observed_at: pd.Series, min_rows: int = 3,
) -> tuple[pd.DataFrame, pd.DatetimeIndex]:
    """Complete caller-declared calendar and strictly prior observation receipts.

    The index is the start of each simple-return observation. This establishes
    causal admissibility of the supplied claims, not authenticity of the
    calendar, returns, base currency or observation timestamps.
    """
    x = finite_returns(training, min_rows=min_rows)
    if not isinstance(x.index, pd.DatetimeIndex) or str(x.index.tz) != "UTC":
        raise ValueError("training requires ordered UTC return labels")
    if not isinstance(expected_return_labels, pd.DatetimeIndex) or not x.index.equals(expected_return_labels):
        raise ValueError("training labels must match the declared complete observation calendar")
    decision = utc_timestamp(decision_at, "decision")
    if x.index[-1] >= decision:
        raise ValueError("training labels must be strictly prior to decision")
    if not isinstance(return_observed_at, pd.Series) or not return_observed_at.index.equals(x.index):
        raise ValueError("return observation clocks must match the entire training index")
    observed = pd.DatetimeIndex([utc_timestamp(v, "return observed") for v in return_observed_at])
    if (observed <= x.index).any() or (observed >= decision).any():
        raise ValueError("training returns must be observed after their start and strictly before decision")
    if (x.to_numpy() < -1).any():
        raise ValueError("simple returns cannot be below -100%")
    return x, observed
