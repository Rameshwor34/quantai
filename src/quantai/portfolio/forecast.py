"""Exploratory risk forecast evaluation, not an execution or investment system.

Loss is signed: a positive number is a loss, a negative number is a gain.
The historical estimator uses the inverse empirical CDF (no interpolation)
and integrates exactly the worst (1-alpha) fraction of probability mass.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

from quantai.portfolio._inputs import confidence, positive_integer
from quantai.validate.inputs import bootstrap_settings, finite_vector, validate_index


def historical_loss_tail(returns, alpha: float = 0.95) -> tuple[float, float]:
    """Signed empirical quantile and upper-tail mean with fractional boundary mass."""
    confidence(alpha)
    losses = np.sort(-finite_vector(returns, "returns"))
    if not len(losses):
        raise ValueError("historical loss tail requires observations")
    n = len(losses)
    rank = math.ceil(alpha * n)
    # Clamp to the nonempty empirical sample; no distributional extrapolation.
    rank = max(1, min(rank, n))
    mass = (1 - alpha) * n
    whole = min(int(math.floor(mass)), n - 1)
    fractional = mass - whole
    es = (losses[n - whole :].sum() + fractional * losses[n - whole - 1]) / mass
    return float(losses[rank - 1]), float(es)


def rolling_loss_forecasts(
    returns: pd.Series, *, window: int = 120, alpha: float = 0.95
) -> pd.DataFrame:
    """Forecast each observation from the preceding window only.

    The caller must supply a predetermined or already-as-issued portfolio return
    series; a full-sample optimised portfolio would invalidate the evaluation.
    """
    if not isinstance(returns, pd.Series):
        raise ValueError("returns must be an ordered labelled series")
    window = positive_integer(window, "window", minimum=2)
    confidence(alpha)
    values = finite_vector(returns, "returns")
    if len(values) <= window:
        raise ValueError("forecast evaluation requires observations after the training window")
    rows = []
    for i in range(window, len(values)):
        var, es = historical_loss_tail(values[i - window : i], alpha)
        loss = -values[i]
        rows.append((returns.index[i - 1], var, es, loss, loss > var, loss == var))
    out = pd.DataFrame(
        rows, index=returns.index[window:],
        columns=["train_end", "var", "es", "loss", "exceedance", "tie"],
    )
    out.attrs.update(alpha=float(alpha), window=window, horizon_observations=1)
    return out


def _forecast_arrays(forecasts: pd.DataFrame, alpha: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    validate_index(forecasts.index, "forecasts")
    if "alpha" in forecasts.attrs and forecasts.attrs["alpha"] != alpha:
        raise ValueError("evaluation confidence must match forecast confidence")
    if not forecasts.columns.is_unique or not len(forecasts) or not {"var", "es", "loss"} <= set(forecasts.columns):
        raise ValueError("forecasts require nonempty var, es, loss columns")
    var, es, loss = (finite_vector(forecasts[c], c) for c in ("var", "es", "loss"))
    if np.any(es < var - 1e-12):
        raise ValueError("expected shortfall cannot be below its quantile")
    return var, es, loss


def coverage_diagnostics(forecasts: pd.DataFrame, *, alpha: float) -> dict:
    """Describe strict exceedances, ties, and first-order transition counts.

    Ties are shown separately because the nominal exceedance target is generally
    not identifiable from strict exceedances alone for a discrete distribution.
    Transition rates are descriptive, not independence test p-values.
    """
    confidence(alpha)
    var, _, loss = _forecast_arrays(forecasts, alpha)
    hits = loss > var
    ties = loss == var
    transitions = {f"n{a}{b}": int(((hits[:-1] == a) & (hits[1:] == b)).sum())
                   for a in (0, 1) for b in (0, 1)}
    n00, n01, n10, n11 = (transitions[k] for k in ("n00", "n01", "n10", "n11"))
    return {
        "n": len(hits), "nominal_rate": 1 - alpha, "strict_hits": int(hits.sum()),
        "ties": int(ties.sum()), "strict_rate": float(hits.mean()),
        "weak_rate": float((hits | ties).mean()), "transitions": transitions,
        "rate_after_no_hit": n01 / (n00 + n01) if n00 + n01 else None,
        "rate_after_hit": n11 / (n10 + n11) if n10 + n11 else None,
        "expected_iid_hits": len(hits) * (1 - alpha),
    }


def forecast_diagnostics(forecasts: pd.DataFrame, *, alpha: float) -> dict:
    """Proper quantile pinball score and an ES identification moment.

    Lower pinball means better quantile prediction on the same observations.
    The mean ES residual should be zero under correct joint VaR/ES forecasts;
    it is not a significance test, nor a standalone proper ES scoring rule.
    """
    confidence(alpha)
    var, es, loss = _forecast_arrays(forecasts, alpha)
    error = loss - var
    pinball = np.where(error >= 0, alpha * error, (alpha - 1) * error)
    excess = np.maximum(error, 0.0)
    residual = es - var - excess / (1 - alpha)
    return {"n": len(loss), "mean_pinball": float(pinball.mean()),
            "mean_es_residual": float(residual.mean()), "mean_upper_excess": float(excess.mean())}


def bootstrap_forecast_diagnostics(
    forecasts: pd.DataFrame, *, alpha: float, block_len: int = 10,
    n_boot: int = 1000, level: float = 0.95, seed: int = 42,
) -> dict:
    """Circular moving-block descriptive percentile intervals for paired metrics.

    No retraining occurs; estimates are conditional on the supplied forecast
    sequence. Block length sensitivity and dependent/nonstationary data matter;
    nominal interval coverage is not guaranteed, particularly for rare events.
    """
    confidence(alpha)
    confidence(level)
    var, es, loss = _forecast_arrays(forecasts, alpha)
    n = len(loss)
    bootstrap_settings(n, n_boot, block_len)
    if n < 2 or block_len >= n:
        raise ValueError("bootstrap needs at least two observations and blocks shorter than the sample")
    error = loss - var
    metrics = np.column_stack([
        loss > var, np.where(error >= 0, alpha * error, (alpha - 1) * error),
        es - var - np.maximum(error, 0) / (1 - alpha),
    ])
    rng = np.random.default_rng(seed)
    draws = np.empty((n_boot, 3))
    k = math.ceil(n / block_len)
    offsets = np.arange(block_len)
    for i in range(n_boot):
        starts = rng.integers(0, n, size=k)
        index = ((starts[:, None] + offsets) % n).ravel()[:n]
        draws[i] = metrics[index].mean(axis=0)
    low, high = np.quantile(draws, [(1 - level) / 2, (1 + level) / 2], axis=0)
    names = ("strict_rate", "mean_pinball", "mean_es_residual")
    return {
        "n": n, "block_len": block_len, "n_boot": n_boot, "level": level,
        "intervals": {name: [float(low[i]), float(high[i])] for i, name in enumerate(names)},
        "conditional_on_forecasts": True,
    }


def drawdown_episodes(returns: pd.Series) -> pd.DataFrame:
    """Peak-to-recovery episodes from a unit initial NAV, durations in observations.

    An episode still open at the last observation is reported as censored;
    peak=None signifies the initial NAV before the first return observation.
    """
    if not isinstance(returns, pd.Series):
        raise ValueError("returns must be an ordered labelled series")
    r = finite_vector(returns, "returns")
    if (r < -1).any():
        raise ValueError("simple returns cannot be below -100%")
    nav = np.cumprod(1 + r)
    if not np.isfinite(nav).all():
        raise ValueError("NAV overflow")
    peak, peak_pos = 1., -1
    start = trough = None
    minimum = 0.
    rows = []
    for i, value in enumerate(nav):
        if value >= peak:
            if start is not None:
                rows.append((returns.index[peak_pos] if peak_pos >= 0 else None,
                             returns.index[start], returns.index[trough], returns.index[i],
                             minimum, i - peak_pos, True))
            peak, peak_pos = value, i
            start = trough = None
            minimum = 0.
        else:
            dd = value / peak - 1.
            if start is None:
                start = i
            if dd < minimum:
                minimum, trough = dd, i
    if start is not None:
        rows.append((returns.index[peak_pos] if peak_pos >= 0 else None,
                     returns.index[start], returns.index[trough], None,
                     minimum, len(r) - 1 - peak_pos, False))
    return pd.DataFrame(rows, columns=["peak", "start", "trough", "recovery", "depth",
                                       "duration_observations", "recovered"])
