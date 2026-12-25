"""H4: does price-driven miner entry forecast difficulty better than a naive trend?

Pre-registered design (reports/preregistration.md, fixed 16 Dec 2026):

- target: monthly change in log difficulty;
- candidate: expanding-window OLS of the change on the previous month's BTC price return
  (the last return miners observe before the adjustment);
- benchmark: naive trend = driftless random walk on log difficulty (zero expected change);
- test: Diebold-Mariano, squared-error loss, one-sided (candidate better);
- rule (pre-registered table): H4 is **rejected if there is no significant error reduction**
  (one-sided p >= 0.05).

A robustness check that is *not* pre-registered is reported next to it and labelled as such:
the benchmark becomes a drift-only trend (expanding mean of past changes), so the comparison
isolates what the price term adds over the trend. On real data difficulty grows most months, so
a driftless benchmark can be beaten by the intercept alone.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from quantai.validate.dm import diebold_mariano

MIN_TRAIN = 12
OOS_START = 24


def _forecasts(df: pd.DataFrame, start: int = OOS_START) -> pd.DataFrame:
    if isinstance(start, bool) or not isinstance(start, (int, np.integer)) or start <= MIN_TRAIN:
        raise ValueError("start must be an integer after the minimum training history")
    required = {"month", "difficulty", "ret_price"}
    if not required.issubset(df.columns):
        raise ValueError(f"H4 missing columns: {sorted(required - set(df.columns))}")
    df = df.copy()
    df["month"] = pd.to_datetime(df["month"], errors="raise")
    df = df.sort_values("month").reset_index(drop=True)
    if df["month"].isna().any():
        raise ValueError("H4 month labels must not be missing")
    months = df["month"].dt.to_period("M").astype("int64").to_numpy()
    if len(months) > 1 and np.any(np.diff(months) != 1):
        raise ValueError("H4 requires exactly one observation per consecutive calendar month")
    difficulty = df["difficulty"].to_numpy(dtype=float)
    ret = df["ret_price"].to_numpy(dtype=float)
    if not np.isfinite(difficulty).all() or np.any(difficulty <= 0):
        raise ValueError("H4 difficulty must be positive and finite")
    # First price return can be unavailable because no previous month exists.
    if len(ret) and (np.isinf(ret[0]) or not np.isfinite(ret[1:]).all()):
        raise ValueError("H4 requires finite price returns after the first month")
    dlog_d = np.diff(np.log(difficulty), prepend=np.nan)
    r_lag = np.concatenate([[np.nan], ret[:-1]])
    rows = []
    for t in range(start, len(df)):
        hist = slice(1, t)  # changes 1..t-1 with their lagged returns: all known before month t
        x, y = r_lag[hist], dlog_d[hist]
        ok = np.isfinite(x) & np.isfinite(y)
        if ok.sum() < MIN_TRAIN or not np.isfinite(r_lag[t]) or not np.isfinite(dlog_d[t]):
            continue
        X = np.column_stack([np.ones(ok.sum()), x[ok]])
        beta, *_ = np.linalg.lstsq(X, y[ok], rcond=None)
        rows.append(
            {
                "month": pd.Timestamp(df["month"].iloc[t]).date().isoformat(),
                "actual": float(dlog_d[t]),
                "forecast_price": float(beta[0] + beta[1] * r_lag[t]),
                "forecast_naive": 0.0,
                "forecast_trend": float(np.mean(y[ok])),
                "beta_price": float(beta[1]),
            }
        )
    out = pd.DataFrame(rows)
    if len(out):
        out["err_price"] = out["actual"] - out["forecast_price"]
        out["err_naive"] = out["actual"] - out["forecast_naive"]
        out["err_trend"] = out["actual"] - out["forecast_trend"]
    return out


def _compare(e_c: np.ndarray, e_b: np.ndarray) -> dict:
    dm = diebold_mariano(e_c, e_b, h=1, two_sided=False)
    mse_c, mse_b = float(np.mean(e_c**2)), float(np.mean(e_b**2))
    reduction = bool(np.isfinite(dm.p_value) and dm.p_value < 0.05 and dm.mean_loss_diff > 0)
    return {
        "dm_statistic": dm.statistic,
        "p_value": dm.p_value,
        "p_two_sided": dm.p_two_sided,
        "mean_loss_diff": dm.mean_loss_diff,
        "mse_price": mse_c,
        "mse_benchmark": mse_b,
        "oos_r2": 1.0 - mse_c / mse_b if mse_b > 0 else float("nan"),
        "better": dm.better,
        "error_reduction_significant": reduction,
    }


def h4_test(df: pd.DataFrame, *, data: str, data_note: str, start: int = OOS_START) -> dict:
    """Run the pre-registered H4 test and the labelled drift-trend robustness check.

    ``df`` needs columns month, difficulty and ret_price, with exactly one row per
    consecutive calendar month. Only the initial price return may be missing.
    """
    f = _forecasts(df, start=start)
    if len(f) < 8:
        raise ValueError(f"H4 needs at least 8 out-of-sample months, got {len(f)}")
    pre = _compare(f["err_price"].to_numpy(float), f["err_naive"].to_numpy(float))
    rob = _compare(f["err_price"].to_numpy(float), f["err_trend"].to_numpy(float))
    reduction = pre["error_reduction_significant"]
    return {
        "hypothesis": "H4: Price-driven entry forecasts difficulty better than a naive trend",
        "data": data,
        "data_note": data_note,
        "design": {
            "forecast_target": "monthly change in log difficulty",
            "candidate": "expanding-window OLS on the previous-month price return",
            "benchmark": "naive trend = driftless random walk (zero expected log change)",
            "test": "Diebold-Mariano, squared-error loss, one-sided (candidate better)",
            "oos_start": f["month"].iloc[0],
            "oos_end": f["month"].iloc[-1],
            "n_forecasts": int(len(f)),
        },
        "dm_statistic": pre["dm_statistic"],
        "p_value": pre["p_value"],
        "p_two_sided": pre["p_two_sided"],
        "mean_loss_diff": pre["mean_loss_diff"],
        "mse_price": pre["mse_price"],
        "mse_naive": pre["mse_benchmark"],
        "oos_r2_vs_naive": pre["oos_r2"],
        "better": pre["better"],
        "error_reduction_significant": reduction,
        "rejected": not reduction,
        "rule": "H4 rejected if the price-driven forecast gives no significant error reduction over the naive trend "
        "(one-sided Diebold-Mariano p >= 0.05)",
        "verdict": (
            "H4 not rejected: the price-driven forecast significantly reduces difficulty forecast error"
            if reduction
            else "H4 rejected: no significant error reduction over the naive trend"
        ),
        "robustness_drift_trend": {
            "pre_registered": False,
            "benchmark": "drift-only trend = expanding mean of past monthly log-difficulty changes",
            **rob,
            "reading": (
                "The price term adds significant accuracy over a drift-only trend"
                if rob["error_reduction_significant"]
                else "The price term adds no significant accuracy over a drift-only trend"
            ),
        },
        "last_beta_price": float(f["beta_price"].iloc[-1]),
        "series": f.to_dict(orient="records"),
    }
