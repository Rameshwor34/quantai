"""Factor attribution: how much of a strategy's return is just known risk premia?

Time-series regression of daily strategy returns on the Fama-French five factors plus momentum, with
Newey-West (HAC) standard errors. The intercept is the alpha left after cheap, well-known exposures.
"""

from __future__ import annotations

import io
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm

from quantai.validate.inputs import paired_vectors

FACTORS = ["Mkt-RF", "SMB", "HML", "RMW", "CMA", "Mom"]


def read_french_daily(path: str | Path) -> pd.DataFrame:
    """Parse one Ken French daily CSV zip into decimal returns indexed by date (missing codes -> NaN)."""
    with zipfile.ZipFile(path) as zf:
        text = zf.read(next(n for n in zf.namelist() if n.lower().endswith(".csv"))).decode("latin-1")
    lines = text.splitlines()
    head = next(i for i, ln in enumerate(lines) if ln.startswith(",") and i + 1 < len(lines) and lines[i + 1][:8].isdigit())
    body = [ln for ln in lines[head + 1:] if ln[:8].isdigit()]
    df = pd.read_csv(io.StringIO("\n".join(["date" + lines[head].replace(" ", "")] + body)))
    df["date"] = pd.to_datetime(df["date"].astype(str), format="%Y%m%d")
    df = df.set_index("date").astype(float)
    return df.where(df > -99) / 100.0


def load_six_factors(folder: str | Path) -> pd.DataFrame:
    folder = Path(folder)
    five = read_french_daily(folder / "F-F_Research_Data_5_Factors_2x3_daily_CSV.zip")
    mom = read_french_daily(folder / "F-F_Momentum_Factor_daily_CSV.zip")
    return five.join(mom, how="inner")[[*FACTORS, "RF"]].dropna()


def factor_regression(
    returns: pd.Series,
    factors: pd.DataFrame,
    *,
    self_financing: bool,
    lags: int | None = None,
    periods_per_year: float = 252.0,
) -> dict:
    """OLS with Newey-West errors. Long-only books earn the excess return; long-short books are self-financing."""
    d = pd.concat([returns.rename("y"), factors], axis=1, join="inner").dropna()
    y = d["y"].to_numpy(dtype=float) - (0.0 if self_financing else d["RF"].to_numpy(dtype=float))
    x = np.column_stack([np.ones(len(d)), d[FACTORS].to_numpy(dtype=float)])
    n, k = x.shape
    if n < 60:
        raise ValueError("too few overlapping observations")
    lags = int(np.floor(4 * (n / 100) ** (2 / 9))) if lags is None else int(lags)
    inv = np.linalg.inv(x.T @ x)
    beta = inv @ (x.T @ y)
    e = y - x @ beta
    u = x * e[:, None]
    s = u.T @ u
    for j in range(1, lags + 1):
        g = u[j:].T @ u[:-j]
        s += (1 - j / (lags + 1)) * (g + g.T)
    se = np.sqrt(np.diag(inv @ s @ inv) * n / (n - k))
    t = beta / se
    return {
        "alpha_annual": float(beta[0] * periods_per_year),
        "alpha_ci": [float((beta[0] + q * se[0]) * periods_per_year) for q in (-1.96, 1.96)],
        "alpha_t": float(t[0]),
        "alpha_p": float(2 * norm.sf(abs(t[0]))),
        "betas": {f: float(b) for f, b in zip(FACTORS, beta[1:], strict=True)},
        "t_stats": {f: float(v) for f, v in zip(FACTORS, t[1:], strict=True)},
        "r2": float(1 - (e @ e) / np.sum((y - y.mean()) ** 2)),
        "n_obs": int(n), "hac_lags": lags,
        "start": d.index[0].date().isoformat(), "end": d.index[-1].date().isoformat(),
    }


def break_even_cost_bps(gross: pd.Series, turnover: pd.Series) -> float | None:
    """Linear cost per unit of turnover (bps) at which the mean net return is zero; None if gross <= 0."""
    gross_values, turnover_values = paired_vectors(gross, turnover, ('gross', 'turnover'))
    if len(gross_values) == 0 or np.any(turnover_values < 0):
        raise ValueError('gross and turnover need nonempty observations and nonnegative turnover')
    g, t = float(gross_values.mean()), float(turnover_values.mean())
    return None if g <= 0 or t <= 0 else 1e4 * g / t
