"""Performance and risk metrics. Drawdown, VaR and CVaR are reported as positive magnitudes."""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import kurtosis as _kurtosis
from scipy.stats import skew as _skew

from quantai.validate.empirical_tail import historical_loss_tail
from quantai.validate.inputs import validate_index
from quantai.validate.spa import newey_west_var


def _arr(returns) -> np.ndarray:
    r = np.asarray(returns, dtype=float).ravel()
    return r[np.isfinite(r)]


def sharpe(returns, periods_per_year: float = 252.0, rf: float = 0.0) -> float:
    r = _arr(returns)
    if len(r) < 2:
        return 0.0
    ex = r - rf / periods_per_year
    sd = ex.std(ddof=1)
    if sd <= 1e-15:
        return 0.0
    return float(ex.mean() / sd * np.sqrt(periods_per_year))


def annual_volatility(returns, periods_per_year: float = 252.0) -> float:
    r = _arr(returns)
    if len(r) < 2:
        return 0.0
    return float(r.std(ddof=1) * np.sqrt(periods_per_year))


def cagr(returns, periods_per_year: float = 252.0) -> float:
    r = _arr(returns)
    if len(r) == 0:
        return 0.0
    growth = float(np.prod(1.0 + r))
    if growth <= 0:
        return -1.0
    return float(growth ** (periods_per_year / len(r)) - 1.0)


def validated_nav_path(returns, *, expected_index: pd.Index | None = None,
                       support: pd.Series | None = None) -> pd.DataFrame:
    """Cashflow-free unit NAV and negative drawdown, with explicit gaps.

    A missing/rejected return or unsupported observation makes absolute wealth
    and its running peak unknown from that point. Later returns cannot restart
    wealth; a separate independently reconciled anchor/ledger is needed.
    A known zero NAV is reported exactly; subsequent observations require
    recapitalization and are withheld. Without expected_index only supplied
    labels can be checked; callers must declare the intended calendar.
    """
    values = returns.copy() if isinstance(returns, pd.Series) else pd.Series(returns)
    validate_index(values.index, "returns")
    index = values.index if expected_index is None else expected_index
    validate_index(index, "expected returns")
    if not values.index.isin(index).all():
        raise ValueError("return labels lie outside expected calendar")
    r = values.reindex(index).to_numpy(dtype=float)
    if support is None:
        admitted = np.ones(len(index), dtype=bool)
    else:
        if (not isinstance(support, pd.Series) or not support.index.equals(index)
                or support.isna().any() or not pd.api.types.is_bool_dtype(support.dtype)):
            raise ValueError("support requires one explicit boolean per expected observation")
        admitted = support.to_numpy(dtype=bool)
    nav = np.full(len(index), np.nan)
    dd = np.full(len(index), np.nan)
    states = []
    current, peak = 1., 1.
    stopped = None
    for i, value in enumerate(r):
        if stopped:
            states.append(stopped)
            continue
        if np.isnan(value):
            states.append("missing_return")
            stopped = "prior_gap"
        elif not np.isfinite(value) or value < -1:
            states.append("rejected_return")
            stopped = "prior_gap"
        elif not admitted[i]:
            states.append("unsupported_return")
            stopped = "prior_gap"
        else:
            with np.errstate(over="ignore", under="ignore"):
                candidate = current * (1. + value)
            if not np.isfinite(candidate) or (candidate == 0. and value != -1.):
                states.append("numerical_range")
                stopped = "prior_gap"
                continue
            current = float(candidate)
            peak = max(peak, current)
            nav[i] = current
            dd[i] = current / peak - 1.
            states.append("validated")
            if current == 0.:
                stopped = "after_ruin"
    return pd.DataFrame({"nav": nav, "drawdown": dd, "status": states}, index=index)


def equity_curve(returns, *, expected_index: pd.Index | None = None,
                 support: pd.Series | None = None) -> pd.Series:
    """Cashflow-free NAV chart; gaps and later unanchored wealth remain NaN."""
    nav = validated_nav_path(returns, expected_index=expected_index, support=support)["nav"]
    return nav.rename(returns.name if isinstance(returns, pd.Series) else None)


def drawdown_series(returns, *, expected_index: pd.Index | None = None,
                    support: pd.Series | None = None) -> pd.Series:
    """Negative drawdown from the same validated NAV and initial unit peak."""
    dd = validated_nav_path(returns, expected_index=expected_index, support=support)["drawdown"]
    return dd.rename(returns.name if isinstance(returns, pd.Series) else None)


def max_drawdown(returns) -> float:
    """Maximum drawdown as a positive magnitude (e.g. 0.25 = -25%)."""
    r = _arr(returns)
    if len(r) == 0:
        return 0.0
    eq = np.cumprod(1.0 + r)
    peak = np.maximum(np.maximum.accumulate(eq), 1.0)
    dd = eq / peak - 1.0
    return float(max(0.0, -dd.min()))


def var_historical(returns, alpha: float = 0.95) -> float:
    """Historical VaR at confidence alpha as a positive loss fraction."""
    r = _arr(returns)
    if len(r) == 0:
        return 0.0
    q = float(np.quantile(r, 1.0 - alpha))
    return float(max(0.0, -q))


def cvar_historical(returns, alpha: float = 0.95) -> float:
    """Historical CVaR (expected shortfall) at confidence alpha, positive magnitude."""
    r = _arr(returns)
    if len(r) == 0:
        return 0.0
    q = float(np.quantile(r, 1.0 - alpha))
    tail = r[r <= q]
    if len(tail) == 0:
        return float(max(0.0, -q))
    return float(max(0.0, -tail.mean()))


def turnover(weights: pd.DataFrame) -> float:
    """Average one-way turnover sum_i |dw_i| per rebalance row."""
    if weights is None or weights.empty:
        return 0.0
    # All-NaN rows are hold instructions, not liquidation/re-entry.
    w = weights.dropna(how="all").fillna(0.0)
    if w.empty:
        return 0.0
    diffs = w.diff()
    diffs.iloc[0] = w.iloc[0]
    per_row = diffs.abs().sum(axis=1)
    active = per_row[per_row > 0]
    if len(active) == 0:
        return 0.0
    return float(active.mean())


def sortino(returns, periods_per_year: float = 252.0) -> float:
    r = _arr(returns)
    if len(r) < 2:
        return 0.0
    downside = r[r < 0]
    if len(downside) == 0:
        return float("inf") if r.mean() > 0 else 0.0
    dd = np.sqrt(np.mean(downside**2))
    if dd <= 1e-15:
        return 0.0
    return float(r.mean() / dd * np.sqrt(periods_per_year))


def summarize(
    returns,
    *,
    periods_per_year: float = 252.0,
    weights: pd.DataFrame | None = None,
) -> dict:
    """Headline metrics for a return series (gross or net)."""
    r = _arr(returns)
    n = len(r)
    if n == 0:
        return {
            "sharpe": 0.0,
            "sharpe_per_period": 0.0,
            "cagr": 0.0,
            "annual_volatility": 0.0,
            "max_drawdown": 0.0,
            "var_95": 0.0,
            "cvar_95": 0.0,
            "turnover": 0.0,
            "skew": 0.0,
            "kurtosis": 3.0,
            "hit_rate": 0.0,
            "total_return": 0.0,
            "n_obs": 0,
        }
    sd = r.std(ddof=1) if n > 1 else 0.0
    sr_per = float(r.mean() / sd) if sd > 1e-15 else 0.0
    return {
        "sharpe": float(sr_per * np.sqrt(periods_per_year)),
        "sharpe_per_period": sr_per,
        "cagr": cagr(r, periods_per_year),
        "annual_volatility": annual_volatility(r, periods_per_year),
        "max_drawdown": max_drawdown(r),
        "var_95": var_historical(r, 0.95),
        "cvar_95": cvar_historical(r, 0.95),
        "turnover": turnover(weights) if weights is not None else 0.0,
        "skew": float(_skew(r, bias=False)) if n > 2 and sd > 1e-15 else 0.0,
        "kurtosis": float(_kurtosis(r, fisher=False, bias=False)) if n > 3 and sd > 1e-15 else 3.0,
        "hit_rate": float(np.mean(r > 0)),
        "total_return": float(np.prod(1.0 + r) - 1.0),
        "n_obs": int(n),
    }


def _dated_support(values: pd.Series, expected: pd.DatetimeIndex, label: str) -> tuple[np.ndarray, dict]:
    """Return aligned observations and disjoint support counts, without imputation."""
    if not isinstance(values, pd.Series) or not isinstance(values.index, pd.DatetimeIndex):
        raise ValueError(f"{label} must be a dated series")
    if values.index.hasnans or not values.index.is_unique or not values.index.is_monotonic_increasing:
        raise ValueError(f"{label} dates must be present, unique and increasing")
    if not values.index.isin(expected).all():
        raise ValueError(f"{label} contains dates outside the declared evaluation calendar")
    x = values.reindex(expected).to_numpy(dtype=float)
    missing = np.isnan(x)
    rejected = ~missing & (~np.isfinite(x) | (x < -1.0))
    return x, {"expected": len(expected), "admitted": int((~missing & ~rejected).sum()),
               "missing": int(missing.sum()), "rejected": int(rejected.sum())}


def reconciled_summary(
    returns: pd.Series,
    *,
    expected_dates: pd.DatetimeIndex,
    risk_free_returns: pd.Series,
    currency: str,
    sampling: str,
    risk_free_source: str,
    risk_free_currency: str,
    periods_per_year: float,
    initial_valuation_time: pd.Timestamp,
    tail_alpha: float = 0.95,
    downside_target_return: float = 0.0,
    regular_periods: bool = False,
    hac_lag: int | None = None,
) -> dict:
    """Cash-flow-free, dated performance summary for the financial audit lane.

    Inputs are simple holding-period returns on the same calendar, frequency and
    currency. The caller must establish those facts and the risk-free source's
    as-known lineage; this function cannot certify data rights or availability.
    Missing/rejected strategy observations withhold all performance metrics;
    incomplete risk-free observations withhold only excess-return statistics.
    No legacy metrics or historical artifacts are silently reinterpreted.
    """
    if (not isinstance(expected_dates, pd.DatetimeIndex) or expected_dates.empty
            or expected_dates.hasnans or not expected_dates.is_unique
            or not expected_dates.is_monotonic_increasing):
        raise ValueError("expected dates must be a nonempty, unique, increasing DatetimeIndex")
    if not isinstance(currency, str) or len(currency) != 3 or not currency.isascii() or not currency.isalpha() or currency != currency.upper():
        raise ValueError("currency must be a three-letter uppercase code")
    if risk_free_currency != currency:
        raise ValueError("risk-free currency must match the strategy currency")
    if not isinstance(sampling, str) or not sampling.strip() or not isinstance(risk_free_source, str) or not risk_free_source.strip():
        raise ValueError("sampling and risk-free source must be specified")
    if not np.isfinite(periods_per_year) or periods_per_year <= 0:
        raise ValueError("periods_per_year must be positive and finite")
    if not np.isfinite(tail_alpha) or not 0 < tail_alpha < 1:
        raise ValueError("tail_alpha must be strictly between zero and one")
    if not np.isfinite(downside_target_return) or downside_target_return < -1:
        raise ValueError("downside target must be a finite simple period return >= -1")
    if type(regular_periods) is not bool:
        raise ValueError("regular_periods must be an explicit boolean declaration")
    if hac_lag is not None and (not regular_periods or isinstance(hac_lag, bool)
                               or not isinstance(hac_lag, (int, np.integer))
                               or not 1 <= hac_lag <= len(expected_dates) - 2):
        raise ValueError("HAC lag must be an integer from 1 through n-2 with declared regular periods")
    start = pd.Timestamp(initial_valuation_time)
    if pd.isna(start) or (start.tz is None) != (expected_dates.tz is None) or start >= expected_dates[0]:
        raise ValueError("initial valuation time must precede the first return, with compatible timezone")
    r, support = _dated_support(returns, expected_dates, "returns")
    rf, rf_support = _dated_support(risk_free_returns, expected_dates, "risk-free returns")
    elapsed_years = (expected_dates[-1] - start).total_seconds() / (365.2425 * 86400)
    out = {
        "definition": "cashflow-free simple returns; period-end dates; arithmetic Sharpe with sample SD",
        "currency": currency, "sampling": sampling, "periods_per_year": float(periods_per_year),
        "risk_free_source": risk_free_source, "risk_free_currency": risk_free_currency, "risk_free_definition": "matched same-currency period simple returns",
        "initial_valuation_time": start.isoformat(), "end_time": expected_dates[-1].isoformat(),
        "elapsed_years_act3652425": elapsed_years, "returns_support": support, "risk_free_support": rf_support,
        "raw_sharpe": None, "excess_sharpe": None, "total_return": None, "cagr_elapsed": None,
        "annual_volatility": None, "max_drawdown": None,
        "tail_risk": {"alpha": float(tail_alpha), "definition": "signed loss inverse ECDF VaR; exact fractional worst-tail probability ES",
                      "signed_var": None, "signed_es": None, "loss_magnitude_var": None, "loss_magnitude_es": None,
                      "fractional_tail_observation_mass": None},
        "downside": {"target_period_return": float(downside_target_return), "all_period_target_semideviation": None,
                     "conditional_downside_rms": None, "target_sortino_annualized": None,
                     "below_target_count": None, "support": None},
        "period_outcome": {"positive_count": None, "zero_count": None, "negative_count": None,
                           "positive_fraction": None, "mean_period_return": None, "payoff_ratio": None},
        "hac": {"regular_periods_declared": regular_periods, "lag": int(hac_lag) if hac_lag is not None else None,
                "definition": "Bartlett Newey-West long-run variance, observation lags; descriptive, not a confidence interval",
                "raw_annual_volatility": None, "raw_sharpe": None, "excess_sharpe": None},
        "withheld": [],
    }
    if support["admitted"] != support["expected"]:
        out["withheld"].append("incomplete or rejected strategy returns; no missing-value assumption")
        return out
    # A -100% observation ends an unlevered NAV; subsequent returns would
    # require recapitalization, which is outside this cashflow-free summary.
    if (r[:-1] == -1).any():
        out["withheld"].append("returns after complete capital loss require a cashflow ledger")
        return out
    # Log wealth handles a finite endpoint even if interim wealth would
    # overflow in ordinary cumulative products. Initial capital is a peak.
    with np.errstate(divide="ignore"):
        log_path = np.cumsum(np.log1p(r))
    log_growth = float(log_path[-1])
    with np.errstate(over="ignore"):
        wealth = float(np.exp(log_growth))
    if not np.isfinite(wealth):
        out["withheld"].append("non-finite compounded wealth")
        return out
    with np.errstate(over="ignore"):
        annual_growth = float(np.expm1(log_growth / elapsed_years))
    log_peak = np.maximum(np.maximum.accumulate(log_path), 0.)
    drawdown = float(np.max(-np.expm1(log_path - log_peak)))
    out.update(total_return=wealth - 1, cagr_elapsed=annual_growth if np.isfinite(annual_growth) else None,
               max_drawdown=drawdown)
    if out["cagr_elapsed"] is None:
        out["withheld"].append("non-finite elapsed CAGR")
    def finite_or_none(value):
        return float(value) if value is not None and np.isfinite(value) else None

    signed_var, signed_es = historical_loss_tail(r, float(tail_alpha))
    out["tail_risk"].update(signed_var=finite_or_none(signed_var), signed_es=finite_or_none(signed_es),
                            loss_magnitude_var=max(0., signed_var) if np.isfinite(signed_var) else None,
                            loss_magnitude_es=max(0., signed_es) if np.isfinite(signed_es) else None,
                            fractional_tail_observation_mass=float((1. - tail_alpha) * len(r)))
    downside = np.minimum(r - downside_target_return, 0.)
    negative = downside[downside < 0]
    all_rms = float(np.sqrt(np.mean(downside**2)))
    conditional_rms = float(np.sqrt(np.mean(negative**2))) if len(negative) else None
    downside_ratio = float((r.mean() - downside_target_return) / all_rms * np.sqrt(periods_per_year)) if all_rms > 1e-15 else None
    out["downside"].update(all_period_target_semideviation=finite_or_none(all_rms),
                           conditional_downside_rms=finite_or_none(conditional_rms),
                           target_sortino_annualized=finite_or_none(downside_ratio) if len(r) >= 2 else None,
                           below_target_count=len(negative), support=len(r))
    positive, losses = r[r > 0], r[r < 0]
    payoff = positive.mean() / -losses.mean() if len(positive) and len(losses) else None
    out["period_outcome"].update(positive_count=len(positive), zero_count=int((r == 0).sum()),
                                 negative_count=len(losses), positive_fraction=len(positive)/len(r),
                                 mean_period_return=finite_or_none(r.mean()), payoff_ratio=finite_or_none(payoff))
    if hac_lag is None:
        out["withheld"].append("HAC metrics require declared regular periods and an explicit observation lag")
    if len(r) < 2:
        out["withheld"].append("fewer than two returns; volatility and Sharpe undefined")
        return out
    sd = float(r.std(ddof=1))
    factor = float(np.sqrt(periods_per_year))
    out["annual_volatility"] = sd * factor if np.isfinite(sd * factor) else None
    if np.isfinite(sd) and sd > 1e-15:
        raw = float(r.mean() / sd * factor)
        out["raw_sharpe"] = raw if np.isfinite(raw) else None
    if out["raw_sharpe"] is None:
        out["withheld"].append("raw Sharpe undefined: degenerate or non-finite sample")
    elif hac_lag is not None:
        lrv = newey_west_var(r, lag=hac_lag)
        # The legacy NW helper floors its variance for studentisation; do not
        # turn that floor into a large financial ratio.
        if np.isfinite(lrv) and lrv > 1e-18:
            out["hac"]["raw_annual_volatility"] = finite_or_none(np.sqrt(lrv) * factor)
            out["hac"]["raw_sharpe"] = finite_or_none(r.mean() / np.sqrt(lrv) * factor)
    if rf_support["admitted"] != rf_support["expected"]:
        out["withheld"].append("excess Sharpe withheld: risk-free period support incomplete")
    else:
        excess = r - rf
        sd_excess = float(excess.std(ddof=1))
        if np.isfinite(sd_excess) and sd_excess > 1e-15:
            ratio = float(excess.mean() / sd_excess * factor)
            out["excess_sharpe"] = ratio if np.isfinite(ratio) else None
            if hac_lag is not None:
                lrv = newey_west_var(excess, lag=hac_lag)
                if np.isfinite(lrv) and lrv > 1e-18:
                    out["hac"]["excess_sharpe"] = finite_or_none(excess.mean() / np.sqrt(lrv) * factor)
        if out["excess_sharpe"] is None:
            out["withheld"].append("excess Sharpe undefined: degenerate or non-finite sample")
    return out
