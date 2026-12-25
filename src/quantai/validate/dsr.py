"""Deflated Sharpe Ratio (Bailey & Lopez de Prado, 2014) and Probabilistic Sharpe Ratio.

DSR = Phi[(SR - SR*) * sqrt(T - 1) / sqrt(1 - g3*SR + (g4 - 1)/4 * SR^2)]
SR* = sigma_SR * [(1 - gamma) * Phi^-1(1 - 1/N) + gamma * Phi^-1(1 - 1/(N*e))]
SR is per period, g3 skewness, g4 raw kurtosis, N trials, gamma = 0.5772.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.stats import kurtosis as _kurtosis
from scipy.stats import norm
from scipy.stats import skew as _skew

EULER_GAMMA = 0.5772156649015329


@dataclass
class DSRResult:
    dsr: float
    psr: float
    sharpe: float
    sharpe_annualized: float
    sr_star: float
    sr_std: float
    n_trials: int
    n_obs: int
    skew: float
    kurtosis: float
    periods_per_year: float

    def to_dict(self) -> dict:
        return {
            "dsr": self.dsr,
            "psr": self.psr,
            "sharpe": self.sharpe,
            "sharpe_annualized": self.sharpe_annualized,
            "sr_star": self.sr_star,
            "sr_std": self.sr_std,
            "n_trials": self.n_trials,
            "n_obs": self.n_obs,
            "skew": self.skew,
            "kurtosis": self.kurtosis,
            "periods_per_year": self.periods_per_year,
        }


def _clean_returns(returns: np.ndarray) -> np.ndarray:
    r = np.asarray(returns, dtype=float).ravel()
    if np.isinf(r).any():
        raise ValueError("infinite return evidence")
    return r[np.isfinite(r)]


def per_period_sharpe(returns: np.ndarray) -> float:
    r = _clean_returns(returns)
    if len(r) < 2:
        return float("nan")
    sd = r.std(ddof=1)
    if sd <= 1e-15:
        return 0.0
    return float(r.mean() / sd)


def expected_max_sharpe(sr_std: float, n_trials: int) -> float:
    """SR* = sigma_SR * [(1-gamma)*Phi^-1(1-1/N) + gamma*Phi^-1(1-1/(N*e))]."""
    if isinstance(n_trials, bool) or not isinstance(n_trials, (int, np.integer)) or n_trials < 1:
        raise ValueError("n_trials must be a positive integer")
    if not np.isfinite(sr_std) or sr_std < 0:
        raise ValueError("sr_std must be finite and nonnegative")
    n = int(n_trials)
    if n <= 1:
        return 0.0
    a = (1.0 - EULER_GAMMA) * norm.isf(1.0 / n)
    b = EULER_GAMMA * norm.isf(1.0 / (n * np.e))
    return float(sr_std * (a + b))


def probabilistic_sharpe_ratio(
    returns: np.ndarray,
    sr_benchmark: float = 0.0,
    periods_per_year: float = 252.0,
) -> float:
    """P(SR > sr_benchmark) (per-period SR), Bailey & Lopez de Prado (2012/2014)."""
    r = _clean_returns(returns)
    t = len(r)
    if not np.isfinite(sr_benchmark) or not np.isfinite(periods_per_year) or periods_per_year <= 0:
        raise ValueError("invalid PSR inputs")
    if t < 4 or r.std(ddof=1) <= 1e-15:
        return float("nan")
    sr = per_period_sharpe(r)
    if not np.isfinite(sr):
        return float("nan")
    g3 = float(_skew(r, bias=False))
    g4 = float(_kurtosis(r, fisher=False, bias=False))
    var_term = 1.0 - g3 * sr + (g4 - 1.0) / 4.0 * sr * sr
    if var_term <= 0:
        return float("nan")
    z = (sr - sr_benchmark) * np.sqrt(t - 1.0) / np.sqrt(var_term)
    return float(norm.cdf(z))


def deflated_sharpe_ratio(
    returns: np.ndarray,
    n_trials: int = 1,
    *,
    trial_srs: np.ndarray | list[float] | None = None,
    sr_std: float | None = None,
    periods_per_year: float = 252.0,
) -> DSRResult:
    """Deflated Sharpe Ratio. ``returns`` are per-period returns of the best strategy.

    ``trial_srs`` (per-period Sharpe of every trial) or ``sr_std`` (cross-trial std of
    per-period SR) estimate sigma_SR. With N > 1 and neither given, the null sampling
    std of SR sqrt((1 + 0.5*SR^2)/(T-1)) is used as a conservative proxy.
    """
    r = _clean_returns(returns)
    t = len(r)
    expected_max_sharpe(0.0, n_trials)
    n = int(n_trials)
    if not np.isfinite(periods_per_year) or periods_per_year <= 0:
        raise ValueError("invalid annualization")
    if sr_std is not None and (not np.isfinite(sr_std) or sr_std < 0):
        raise ValueError("invalid cross-trial Sharpe standard deviation")
    if trial_srs is not None and (np.asarray(trial_srs).ndim != 1 or not np.isfinite(np.asarray(trial_srs, dtype=float)).all()):
        raise ValueError("trial Sharpe evidence must be a finite vector")
    if t < 4 or r.std(ddof=1) <= 1e-15:
        nan = float("nan")
        return DSRResult(nan, nan, nan, nan, nan, nan, n, t, nan, nan, periods_per_year)
    sr = per_period_sharpe(r)
    g3 = float(_skew(r, bias=False))
    g4 = float(_kurtosis(r, fisher=False, bias=False))
    if trial_srs is not None and len(trial_srs) > 1:
        arr = np.asarray(trial_srs, dtype=float)
        arr = arr[np.isfinite(arr)]
        sigma_sr = float(np.std(arr, ddof=1)) if len(arr) > 1 else 0.0
    elif sr_std is not None:
        sigma_sr = float(sr_std)
    else:
        sigma_sr = float(np.sqrt((1.0 + 0.5 * sr * sr) / (t - 1.0)))
    sr_star = expected_max_sharpe(sigma_sr, n)
    var_term = 1.0 - g3 * sr + (g4 - 1.0) / 4.0 * sr * sr
    if var_term <= 0:
        dsr = float("nan")
    else:
        z = (sr - sr_star) * np.sqrt(t - 1.0) / np.sqrt(var_term)
        dsr = float(norm.cdf(z))
    psr = probabilistic_sharpe_ratio(r, sr_benchmark=sr_star, periods_per_year=periods_per_year)
    return DSRResult(
        dsr=dsr,
        psr=psr,
        sharpe=sr,
        sharpe_annualized=sr * float(np.sqrt(periods_per_year)),
        sr_star=float(sr_star),
        sr_std=float(sigma_sr),
        n_trials=n,
        n_obs=t,
        skew=g3,
        kurtosis=g4,
        periods_per_year=float(periods_per_year),
    )
