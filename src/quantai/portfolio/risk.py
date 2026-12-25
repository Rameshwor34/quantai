"""Risk Studio payloads: optimisation, frontier, rolling VaR/CVaR, stress windows, heat-map."""

from __future__ import annotations

import numpy as np
import pandas as pd

from quantai.portfolio._inputs import finite_returns, positive_integer
from quantai.portfolio.cvar import (
    efficient_frontier,
    empirical_var_cvar,
    optimise_portfolio,
    rolling_var_cvar,
    stress_windows,
)


def clean_returns_frame(returns: pd.DataFrame) -> pd.DataFrame:
    x = finite_returns(returns)
    x.index = pd.to_datetime(x.index, errors="raise")
    if x.index.hasnans or not x.index.is_unique or not x.index.is_monotonic_increasing:
        raise ValueError("risk dates must be nonmissing, unique and increasing")
    return x


def rolling_weights_heatmap(
    returns: pd.DataFrame,
    method: str = "hrp",
    *,
    alpha: float = 0.95,
    bounds: tuple[float, float] = (0.0, 1.0),
    lookback: int = 252,
    n_rebalances: int = 18,
    periods_per_year: float = 252.0,
) -> dict:
    """Re-optimise monthly on a trailing window to show weight drift over time."""
    lookback = positive_integer(lookback, "lookback", minimum=3)
    n_rebalances = positive_integer(n_rebalances, "n_rebalances")
    x = clean_returns_frame(returns)
    n = len(x)
    empty = {"dates": [], "assets": [str(c) for c in x.columns], "values": [],
             "avg_turnover": 0.0, "lookback_observations": None, "errors": []}
    if n < 60:
        return empty
    lb = min(lookback, max(60, n // 3))
    dates_idx = pd.DatetimeIndex(x.index)
    month_ends = pd.Series(dates_idx, index=dates_idx).groupby(dates_idx.to_period("M")).tail(1).index
    candidates = [d for d in month_ends if x.index.get_loc(d) >= lb - 1]
    if not candidates:
        return empty
    # Include the latest eligible month, even when the candidate count is not a
    # multiple of the display budget. For one point, show the latest.
    count = min(n_rebalances, len(candidates))
    positions = np.linspace(0, len(candidates) - 1, count, dtype=int) if count > 1 else [len(candidates) - 1]
    chosen = [candidates[i] for i in positions]
    errors: list[dict] = []
    dates_out: list[str] = []
    rows: list[list[float]] = []
    prev_w: np.ndarray | None = None
    turns: list[float] = []
    for d in chosen:
        pos = int(x.index.get_loc(d))
        window = x.iloc[max(0, pos - lb + 1) : pos + 1]
        try:
            res = optimise_portfolio(
                window, method, alpha=alpha, bounds=bounds, periods_per_year=periods_per_year
            )
        except (ValueError, ArithmeticError) as exc:
            errors.append({"date": pd.Timestamp(d).date().isoformat(), "reason": type(exc).__name__})
            continue
        w = np.array([res["weights"][str(a)] for a in x.columns], dtype=float)
        if prev_w is not None:
            # One-way target-weight turnover is half the sum of absolute changes.
            # This is not a trade simulation with intervening weight drift.
            turns.append(float(np.abs(w - prev_w).sum() / 2.0))
        prev_w = w
        dates_out.append(pd.Timestamp(d).date().isoformat())
        rows.append([round(float(v), 5) for v in w])
    return {
        "dates": dates_out,
        "assets": [str(c) for c in x.columns],
        "values": rows,
        "avg_turnover": float(np.mean(turns)) if turns else 0.0,
        "lookback_observations": lb,
        "errors": errors,
    }


def risk_analysis(
    returns: pd.DataFrame,
    method: str = "hrp",
    *,
    alpha: float = 0.95,
    bounds: tuple[float, float] = (0.0, 1.0),
    periods_per_year: float = 252.0,
    include_heatmap: bool = True,
) -> dict:
    """Full Risk Studio payload for one (returns_set, method, alpha, bounds) choice."""
    x = clean_returns_frame(returns)
    base = optimise_portfolio(x, method, alpha=alpha, bounds=bounds, periods_per_year=periods_per_year)
    w = pd.Series([base["weights"][str(a)] for a in x.columns], index=x.columns, name="weight")
    port = pd.Series(x.to_numpy(dtype=float) @ w.to_numpy(dtype=float), index=x.index)

    # Frontier + method comparison markers (HRP vs mean-variance vs 1/N vs min-CVaR).
    diagnostics: list[dict] = []
    try:
        frontier = efficient_frontier(x, bounds, periods_per_year=periods_per_year)
    except (ValueError, ArithmeticError) as exc:
        frontier = []
        diagnostics.append({"component": "frontier", "reason": type(exc).__name__})
    markers: dict[str, dict] = {}
    comparison: list[dict] = []
    for m in ("hrp", "mean_variance", "equal_weight", "min_cvar"):
        try:
            res_m = optimise_portfolio(x, m, alpha=alpha, bounds=bounds, periods_per_year=periods_per_year)
        except (ValueError, ArithmeticError) as exc:
            diagnostics.append({"component": m, "reason": type(exc).__name__})
            continue
        mets = res_m["metrics"]
        markers[m] = {
            "ann_return": float(mets["ann_return"]),
            "ann_vol": float(mets["ann_vol"]),
            "sharpe": float(mets["sharpe"]),
            "cvar": float(mets["cvar"]),
            "var": float(mets["var"]),
        }
        comparison.append(
            {
                "method": m,
                "ann_return": float(mets["ann_return"]),
                "ann_vol": float(mets["ann_vol"]),
                "sharpe": float(mets["sharpe"]),
                "var": float(mets["var"]),
                "cvar": float(mets["cvar"]),
                "max_drawdown": float(mets["max_drawdown"]),
                "effective_n": float(mets["effective_n"]),
            }
        )

    roll = rolling_var_cvar(port, window=60, alpha=alpha)
    if not roll.empty:
        roll = roll.iloc[:: max(1, len(roll) // 260)].copy()
        rolling = [
            {
                "date": pd.Timestamp(r.date).date().isoformat(),
                "var": round(float(r.var), 6),
                "cvar": round(float(r.cvar), 6),
            }
            for r in roll.itertuples(index=False)
        ]
    else:
        rolling = []

    stress = stress_windows(x, w, top_n=4)
    heat = (
        rolling_weights_heatmap(
            x, method, alpha=alpha, bounds=bounds, periods_per_year=periods_per_year
        )
        if include_heatmap
        else {"dates": [], "assets": [str(c) for c in x.columns], "values": [], "avg_turnover": 0.0}
    )
    corr = x.corr()
    var_a, cvar_a = empirical_var_cvar(port, alpha)
    out = {
        "config": {
            "returns_set": None,
            "method": base["method"],
            "alpha": float(alpha),
            "bounds": [float(bounds[0]), float(bounds[1])],
            "periods_per_year": float(periods_per_year),
        },
        "weights": base["weights"],
        "weight_policy": base["weight_policy"],
        "diagnostics": diagnostics,
        "VaR": float(var_a),
        "CVaR": float(cvar_a),
        "var_95": float(base["var_95"]),
        "cvar_95": float(base["cvar_95"]),
        "metrics": base["metrics"],
        "turnover": {
            "avg_one_way": float(heat.get("avg_turnover", 0.0)),
            "rebalances": len(heat.get("dates", [])),
            "method": "half-L1 change in displayed target weights; excludes market drift",
        },
        "frontier": frontier,
        "markers": markers,
        "comparison": comparison,
        "rolling": rolling,
        "stress": stress,
        "heatmap": {
            "dates": heat.get("dates", []),
            "assets": heat.get("assets", []),
            "values": heat.get("values", []),
            "lookback_observations": heat.get("lookback_observations"),
            "errors": heat.get("errors", []),
        },
        "correlations": {
            "assets": [str(c) for c in x.columns],
            "undefined_assets": [str(c) for c in corr.columns if pd.isna(corr.at[c, c])],
            "values": [[round(float(v), 4) for v in row] for row in corr.fillna(0.0).to_numpy()],
        },
        "start": x.index[0].date().isoformat(),
        "end": x.index[-1].date().isoformat(),
        "n_obs": int(len(x)),
    }
    return out
