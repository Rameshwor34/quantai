"""White's Reality Check (2000) and Hansen's Superior Predictive Ability test (2005).

H0: no strategy in the set beats the benchmark in expected value.
Bootstrap: circular block bootstrap, statistics studentised by Newey-West variances.
Hansen's three p-values: lower <= consistent <= upper (conservative bound).
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from quantai.validate.bootstrap import default_block_len
from quantai.validate.inputs import bootstrap_settings, finite_matrix, finite_vector


@dataclass
class SPAResult:
    statistic: float
    p_value: float
    p_lower: float
    p_consistent: float
    p_upper: float
    best: str
    means: dict[str, float] = field(default_factory=dict)
    t_stats: dict[str, float] = field(default_factory=dict)
    n_boot: int = 0
    block_len: int = 0
    n_obs: int = 0

    def to_dict(self) -> dict:
        return {
            "statistic": self.statistic,
            "p_value": self.p_value,
            "p_lower": self.p_lower,
            "p_consistent": self.p_consistent,
            "p_upper": self.p_upper,
            "best": self.best,
            "means": self.means,
            "t_stats": self.t_stats,
            "n_boot": self.n_boot,
            "block_len": self.block_len,
            "n_obs": self.n_obs,
        }


def _automatic_lag(t: int) -> int:
    return int(np.floor(4.0 * (t / 100.0) ** (2.0 / 9.0)))


def newey_west_var(x: np.ndarray, lag: int | None = None) -> float:
    """Newey-West long-run variance of a 1D series (Bartlett kernel)."""
    x = np.asarray(x, dtype=float)
    x = x[np.isfinite(x)]
    t = len(x)
    if t < 2:
        return float("nan")
    xc = x - x.mean()
    lags = _automatic_lag(t) if lag is None else int(lag)
    lags = max(0, min(lags, t - 2))
    gamma0 = float(np.dot(xc, xc) / t)
    var = gamma0
    for j in range(1, lags + 1):
        w = 1.0 - j / (lags + 1.0)
        gj = float(np.dot(xc[j:], xc[:-j]) / t)
        var += 2.0 * w * gj
    return max(var, 1e-18)


def _relative_returns(returns_matrix, benchmark) -> tuple[np.ndarray, list[str]]:
    r, names = finite_matrix(returns_matrix, "returns_matrix")
    t = r.shape[0]
    if t < 5:
        raise ValueError("returns_matrix needs at least 5 time rows")
    if benchmark is None:
        bench = np.zeros(t)
    else:
        bench = finite_vector(benchmark, "benchmark")
        if len(bench) != t:
            raise ValueError("benchmark and returns_matrix must have equal lengths")
        if (
            isinstance(returns_matrix, pd.DataFrame)
            and isinstance(benchmark, pd.Series)
            and not returns_matrix.index.equals(benchmark.index)
        ):
            raise ValueError("benchmark and returns_matrix must have identical ordered observation indices")
    d = r - bench[:, None]
    if not np.isfinite(d).all():
        raise ValueError("relative returns must be finite")
    return d, names


def _bootstrap_means(d: np.ndarray, n_boot: int, block_len: int, seed: int) -> np.ndarray:
    t = d.shape[0]
    rng = np.random.default_rng(seed)
    n_blocks = int(np.ceil(t / block_len))
    starts = rng.integers(0, t, size=(int(n_boot), n_blocks))
    offsets = np.arange(block_len)
    idx = (starts[:, :, None] + offsets[None, None, :]) % t
    idx = idx.reshape(int(n_boot), n_blocks * block_len)[:, :t]
    out = np.empty((int(n_boot), d.shape[1]))
    chunk = 250
    for i in range(0, int(n_boot), chunk):
        sub = idx[i : i + chunk]
        out[i : i + chunk] = d[sub].mean(axis=1)
    return out


def reality_check(
    returns_matrix,
    benchmark: np.ndarray | pd.Series | None = None,
    *,
    n_boot: int = 1000,
    block_len: int | None = None,
    seed: int = 42,
) -> dict:
    """White's (2000) Reality Check for data snooping."""
    d, names = _relative_returns(returns_matrix, benchmark)
    t, m = d.shape
    dbar = d.mean(axis=0)
    v_stat = float(np.sqrt(t) * np.max(dbar))
    bl = block_len if block_len is not None else default_block_len(t)
    bootstrap_settings(t, n_boot, bl)
    boot_means = _bootstrap_means(d, int(n_boot), bl, int(seed))
    boot_stats = np.sqrt(t) * np.max(boot_means - dbar[None, :], axis=1)
    p_value = float(np.mean(boot_stats >= v_stat - 1e-12))
    return {
        "statistic": v_stat,
        "p_value": p_value,
        "best": names[int(np.argmax(dbar))],
        "means": {names[k]: float(dbar[k]) for k in range(m)},
        "n_boot": int(n_boot),
        "block_len": int(bl),
        "n_obs": int(t),
        "seed": int(seed),
    }


def spa_test(
    returns_matrix,
    benchmark: np.ndarray | pd.Series | None = None,
    *,
    n_boot: int = 1000,
    block_len: int | None = None,
    seed: int = 42,
) -> SPAResult:
    """Hansen's (2005) SPA test with lower, consistent and upper p-values."""
    d, names = _relative_returns(returns_matrix, benchmark)
    t, m = d.shape
    dbar = d.mean(axis=0)
    omega = np.sqrt(np.array([newey_west_var(d[:, k]) for k in range(m)]))
    omega = np.maximum(omega, 1e-12)
    t_stats = np.sqrt(t) * dbar / omega
    statistic = float(max(0.0, np.max(t_stats)))
    bl = block_len if block_len is not None else default_block_len(t)
    bootstrap_settings(t, n_boot, bl)
    boot_means = _bootstrap_means(d, int(n_boot), bl, int(seed))

    def _p_value(g: np.ndarray) -> float:
        if statistic <= 0.0:
            return 1.0
        stats = np.sqrt(t) * (boot_means - g[None, :]) / omega[None, :]
        boot_max = np.maximum(0.0, np.max(stats, axis=1))
        return float(np.mean(boot_max >= statistic - 1e-12))

    threshold = -omega * np.sqrt(2.0 * np.log(np.log(max(t, 3))) / t)
    g_lower = np.maximum(0.0, dbar)
    g_consistent = np.where(dbar >= threshold, dbar, 0.0)
    g_upper = dbar
    p_cons = _p_value(g_consistent)
    return SPAResult(
        statistic=statistic,
        p_value=p_cons,
        p_lower=_p_value(g_lower),
        p_consistent=p_cons,
        p_upper=_p_value(g_upper),
        best=names[int(np.argmax(t_stats))],
        means={names[k]: float(dbar[k]) for k in range(m)},
        t_stats={names[k]: float(t_stats[k]) for k in range(m)},
        n_boot=int(n_boot),
        block_len=int(bl),
        n_obs=int(t),
    )
