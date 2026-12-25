"""Miner margin / day simulator (guide p.2 and p.4).

    pi = 86400 * H * (S + f) * P * (1 - fee_pool) / (D * 2^32) - kWh * tariff
    kWh = TH/s * J/TH * 0.024;  H in hash/s, S subsidy, D difficulty.

Default assumptions (vary them):
- zero-drift lognormal price, 55% annual volatility
- monthly log-difficulty = 1% + 0.35 * last price return + N(0, 3%)
- -10% extra difficulty change at the April 2028 halving
- fees f = 1.1% of subsidy, pool fee 1%

Analysis and simulation only. No live trading or mining.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from numbers import Integral

import numpy as np

from quantai.mine.rigs import get_rig

SECONDS_PER_DAY = 86400.0
HASHES_PER_TH = 1.0e12
TWO_POW_32 = float(2**32)
SIMULATION_VERSION = "lagged-difficulty-v2"
MAX_PATH_MONTHS = 2_000_000
KWH_PER_THS_DAY_PER_JTH = 0.024  # 86400 s / 3.6e6 J per kWh


@dataclass(frozen=True)
class MarketAssumptions:
    price: float = 47_400.0
    difficulty: float = 134.68e12
    tariff: float = 0.06
    subsidy: float = 3.125
    fee_share: float = 0.011
    pool_fee: float = 0.01
    volatility: float = 0.55
    drift: float = 0.0
    diff_trend: float = 0.01
    diff_price_beta: float = 0.35
    diff_shock_vol: float = 0.03
    initial_price_log_return: float = 0.0
    halving_month: int = 16
    halving_diff_drop: float = -0.10
    horizon_months: int = 24
    n_paths: int = 2000
    seed: int = 42


def _value(name: str, value: float, *, lower=None, upper=None, strict_lower=False) -> float:
    try:
        x = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be numeric") from exc
    if not np.isfinite(x) or (lower is not None and (x < lower or (strict_lower and x == lower))) or (
        upper is not None and x > upper
    ):
        raise ValueError(f"{name} outside finite admissible range")
    return x


def _integer(name: str, value: int, minimum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, Integral) or value < minimum:
        raise ValueError(f"{name} must be an integer >= {minimum}")
    return int(value)


def _market(price, difficulty, subsidy, fee_share, pool_fee) -> tuple[float, ...]:
    return (_value("price", price, lower=0, strict_lower=True),
            _value("difficulty", difficulty, lower=0, strict_lower=True),
            _value("subsidy", subsidy, lower=0), _value("fee_share", fee_share, lower=0),
            _value("pool_fee", pool_fee, lower=0, upper=1))


def revenue_per_ths_day(
    price: float,
    difficulty: float,
    *,
    subsidy: float = 3.125,
    fee_share: float = 0.011,
    pool_fee: float = 0.01,
) -> float:
    """Mining revenue in USD per TH/s per day (before power)."""
    price, difficulty, subsidy, fee_share, pool_fee = _market(price, difficulty, subsidy, fee_share, pool_fee)
    fees = fee_share * subsidy
    denominator = difficulty * TWO_POW_32
    if not np.isfinite(denominator) or denominator <= 0:
        raise ValueError("difficulty cannot be represented in revenue calculation")
    revenue = SECONDS_PER_DAY * HASHES_PER_TH * (subsidy + fees) * price * (1.0 - pool_fee) / denominator
    return _value("revenue", revenue, lower=0)


def kwh_per_ths_day(efficiency_j_th: float) -> float:
    return float(_value("efficiency_j_th", efficiency_j_th, lower=0, strict_lower=True) * KWH_PER_THS_DAY_PER_JTH)


def breakeven_tariff(
    price: float,
    difficulty: float,
    rig: str | dict = "s21_pro",
    *,
    subsidy: float = 3.125,
    fee_share: float = 0.011,
    pool_fee: float = 0.01,
) -> float:
    """Power tariff (USD per kWh) at which daily margin is zero, before hardware/cooling/labour."""
    r = get_rig(rig)
    rev = revenue_per_ths_day(price, difficulty, subsidy=subsidy, fee_share=fee_share, pool_fee=pool_fee)
    kwh = kwh_per_ths_day(float(r["efficiency_j_th"]))
    return float(rev / kwh) if kwh > 0 else 0.0


def miner_margin(
    price: float,
    difficulty: float,
    tariff: float,
    rig: str | dict = "s21_pro",
    *,
    subsidy: float = 3.125,
    fee_share: float = 0.011,
    pool_fee: float = 0.01,
) -> dict:
    """Daily revenue, power cost and margin for one rig (USD per day)."""
    tariff = _value("tariff", tariff, lower=0)
    r = get_rig(rig)
    ths = float(r["hashrate_ths"])
    rev_ths = revenue_per_ths_day(price, difficulty, subsidy=subsidy, fee_share=fee_share, pool_fee=pool_fee)
    kwh_ths = kwh_per_ths_day(float(r["efficiency_j_th"]))
    revenue = ths * rev_ths
    kwh = ths * kwh_ths
    power_cost = kwh * tariff
    margin = revenue - power_cost
    be = rev_ths / kwh_ths
    ratio = tariff / be if be > 0 else None
    if not all(np.isfinite(v) for v in (revenue, kwh, power_cost, margin, be)) or (
        ratio is not None and not np.isfinite(ratio)
    ):
        raise ValueError("miner margin calculation produced non-finite output")
    return {
        "rig": r,
        "price": float(price),
        "difficulty": float(difficulty),
        "tariff": float(tariff),
        "subsidy": float(subsidy),
        "revenue_per_ths_day": float(rev_ths),
        "revenue_usd_day": float(revenue),
        "kwh_day": float(kwh),
        "kwh_per_ths_day": float(kwh_ths),
        "power_cost_usd_day": float(power_cost),
        "margin_usd_day": float(margin),
        "margin_per_ths_day": float(margin / ths) if ths > 0 else 0.0,
        "breakeven_tariff": float(be),
        "margin_at_breakeven_ratio": ratio,
        "profitable": bool(margin > 0),
    }


def halving_scenario(
    price: float,
    difficulty: float,
    tariff: float,
    rig: str | dict = "s21_pro",
    *,
    subsidy: float = 3.125,
    fee_share: float = 0.011,
    pool_fee: float = 0.01,
    halving_diff_drop: float = -0.10,
) -> dict:
    """Margin before and after the next halving (subsidy halves, difficulty drops by 10%)."""
    halving_diff_drop = _value("halving_diff_drop", halving_diff_drop, lower=-1, strict_lower=True, upper=0)
    before = miner_margin(price, difficulty, tariff, rig, subsidy=subsidy, fee_share=fee_share, pool_fee=pool_fee)
    after = miner_margin(
        price,
        difficulty * (1.0 + halving_diff_drop),
        tariff,
        rig,
        subsidy=subsidy / 2.0,
        fee_share=fee_share,
        pool_fee=pool_fee,
    )
    return {
        "before": before,
        "after": after,
        "margin_change": float(after["margin_usd_day"] - before["margin_usd_day"]),
        "breakeven_before": float(before["breakeven_tariff"]),
        "breakeven_after": float(after["breakeven_tariff"]),
    }


def simulate_miner(
    price: float = 47_400.0,
    difficulty: float = 134.68e12,
    tariff: float = 0.06,
    rig: str | dict = "s21_pro",
    *,
    subsidy: float | None = None,
    fee_share: float = 0.011,
    pool_fee: float = 0.01,
    volatility: float = 0.55,
    drift: float = 0.0,
    horizon_months: int = 24,
    n_paths: int = 2000,
    halving_month: int = 16,
    halving_diff_drop: float = -0.10,
    diff_trend: float = 0.01,
    diff_price_beta: float = 0.35,
    diff_shock_vol: float = 0.03,
    initial_price_log_return: float = 0.0,
    seed: int = 42,
) -> dict:
    """Educational Monte Carlo: monthly drift, annual volatility, lagged price-difficulty link."""
    if subsidy is None:
        subsidy = 3.125
    price, difficulty, subsidy, fee_share, pool_fee = _market(price, difficulty, subsidy, fee_share, pool_fee)
    tariff = _value("tariff", tariff, lower=0)
    volatility = _value("volatility", volatility, lower=0)
    drift = _value("drift", drift)
    diff_trend = _value("diff_trend", diff_trend)
    diff_price_beta = _value("diff_price_beta", diff_price_beta)
    diff_shock_vol = _value("diff_shock_vol", diff_shock_vol, lower=0)
    initial_price_log_return = _value("initial_price_log_return", initial_price_log_return)
    halving_diff_drop = _value("halving_diff_drop", halving_diff_drop, lower=-1, strict_lower=True, upper=0)
    h = _integer("horizon_months", horizon_months, 1)
    n = _integer("n_paths", n_paths, 1)
    halving_month = _integer("halving_month", halving_month, 1)
    seed = _integer("seed", seed, 0)
    if h * n > MAX_PATH_MONTHS:
        raise ValueError("simulation exceeds path-month resource budget")
    r = get_rig(rig)
    ths = float(r["hashrate_ths"])
    kwh_day = ths * kwh_per_ths_day(float(r["efficiency_j_th"]))
    rng = np.random.default_rng(int(seed))
    sigma_m = float(volatility) / np.sqrt(12.0)
    with np.errstate(over="ignore", invalid="ignore"):
        mu_m = float(drift) - 0.5 * sigma_m * sigma_m
    if not np.isfinite(mu_m):
        raise ValueError("volatility and drift produce unrepresentable monthly price dynamics")
    try:
        with np.errstate(over="raise", divide="raise", invalid="raise"):
            # paths[t, p]
            p_ret = mu_m + sigma_m * rng.standard_normal((h, n))
            log_p = np.log(price) + np.cumsum(p_ret, axis=0)
            prices = np.exp(log_p)
            lagged_ret = np.vstack([np.full((1, n), initial_price_log_return), p_ret[:-1]])
            dlog = diff_trend + diff_price_beta * lagged_ret + rng.normal(0.0, diff_shock_vol, size=(h, n))
            subs = np.full((h, n), float(subsidy))
            if 1 <= int(halving_month) <= h:
                hm = int(halving_month) - 1
                dlog[hm] += np.log1p(halving_diff_drop)
                subs[hm:] *= 0.5
            log_d = np.log(difficulty) + np.cumsum(dlog, axis=0)
            diffs = np.exp(log_d)
            fees = fee_share * subs
            rev_ths = SECONDS_PER_DAY * HASHES_PER_TH * (subs + fees) * prices * (1.0 - pool_fee) / (diffs * TWO_POW_32)
            margins = ths * rev_ths - kwh_day * float(tariff)
    except FloatingPointError as exc:
        raise ValueError("simulation generated unrepresentable numeric paths") from exc
    if (not np.isfinite(margins).all() or not np.isfinite(prices).all() or not np.isfinite(diffs).all()
            or (diffs <= 0).any() or (prices <= 0).any()):
        raise ValueError("simulation generated non-finite or invalid price/difficulty paths")
    per_month = {
        "p10": np.quantile(margins, 0.10, axis=1),
        "p50": np.quantile(margins, 0.50, axis=1),
        "p90": np.quantile(margins, 0.90, axis=1),
    }
    today = miner_margin(price, difficulty, tariff, r, subsidy=subsidy, fee_share=fee_share, pool_fee=pool_fee)
    halv = halving_scenario(
        price, difficulty, tariff, r, subsidy=subsidy, fee_share=fee_share, pool_fee=pool_fee,
        halving_diff_drop=halving_diff_drop,
    )
    from quantai.mine.diagnostics import path_risk

    loss_prob = float(np.mean(margins < 0.0))
    return {
        "assumptions": {
            "simulation_version": SIMULATION_VERSION,
            "price_return_units": "monthly log return; volatility annualized",
            "difficulty_driver": "previous monthly log return",
            "initial_price_log_return": initial_price_log_return,
            "halving_diff_drop_units": "fractional change in difficulty level",
            "loss_probability_units": "share of sampled path-months with negative daily operating margin",
            "price": float(price),
            "difficulty": float(difficulty),
            "tariff": float(tariff),
            "rig": r["id"],
            "subsidy": float(subsidy),
            "fee_share": float(fee_share),
            "pool_fee": float(pool_fee),
            "volatility": float(volatility),
            "drift": float(drift),
            "horizon_months": h,
            "n_paths": n,
            "halving_month": int(halving_month),
            "halving_diff_drop": float(halving_diff_drop),
            "diff_trend": float(diff_trend),
            "diff_price_beta": float(diff_price_beta),
            "diff_shock_vol": float(diff_shock_vol),
            "seed": int(seed),
        },
        "margin": today,
        "breakeven": float(today["breakeven_tariff"]),
        "loss_probability": loss_prob,
        "path_risk": path_risk(margins),
        "prob_any_month_loss": float(np.mean((margins < 0).any(axis=0))),
        "prob_all_months_loss": float(np.mean((margins < 0).all(axis=0))),
        "prob_loss_first_month": float(np.mean(margins[0] < 0.0)),
        "prob_loss_final_month": float(np.mean(margins[-1] < 0.0)),
        "halving": halv,
        "months": list(range(1, h + 1)),
        "quantiles": {
            "p10": [float(x) for x in per_month["p10"]],
            "p50": [float(x) for x in per_month["p50"]],
            "p90": [float(x) for x in per_month["p90"]],
        },
        "breakeven_by_rig": {
            key: breakeven_tariff(price, difficulty, key, subsidy=subsidy, fee_share=fee_share, pool_fee=pool_fee)
            for key in ("s19j_pro", "s21_pro", "s21_xp")
        },
        "note": "Simulation only. Not a forecast. Not financial advice. No live mining.",
    }


def assumptions_dict(a: MarketAssumptions) -> dict:
    return asdict(a)
