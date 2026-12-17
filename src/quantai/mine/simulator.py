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

import numpy as np

from quantai.mine.rigs import get_rig

SECONDS_PER_DAY = 86400.0
HASHES_PER_TH = 1.0e12
TWO_POW_32 = float(2**32)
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
    halving_month: int = 16
    halving_diff_drop: float = -0.10
    horizon_months: int = 24
    n_paths: int = 2000
    seed: int = 42


def revenue_per_ths_day(
    price: float,
    difficulty: float,
    *,
    subsidy: float = 3.125,
    fee_share: float = 0.011,
    pool_fee: float = 0.01,
) -> float:
    """Mining revenue in USD per TH/s per day (before power)."""
    if difficulty <= 0:
        raise ValueError("difficulty must be positive")
    fees = fee_share * subsidy
    return float(
        SECONDS_PER_DAY * HASHES_PER_TH * (subsidy + fees) * price * (1.0 - pool_fee) / (difficulty * TWO_POW_32)
    )


def kwh_per_ths_day(efficiency_j_th: float) -> float:
    return float(efficiency_j_th * KWH_PER_THS_DAY_PER_JTH)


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
    r = get_rig(rig)
    ths = float(r["hashrate_ths"])
    rev_ths = revenue_per_ths_day(price, difficulty, subsidy=subsidy, fee_share=fee_share, pool_fee=pool_fee)
    kwh_ths = kwh_per_ths_day(float(r["efficiency_j_th"]))
    revenue = ths * rev_ths
    kwh = ths * kwh_ths
    power_cost = kwh * tariff
    margin = revenue - power_cost
    be = rev_ths / kwh_ths if kwh_ths > 0 else 0.0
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
        "margin_at_breakeven_ratio": float(tariff / be) if be > 0 else float("inf"),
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
    seed: int = 42,
) -> dict:
    """Monte Carlo miner margin with price/difficulty paths and a halving scenario."""
    if subsidy is None:
        subsidy = 3.125 if horizon_months >= 0 else 3.125
    r = get_rig(rig)
    ths = float(r["hashrate_ths"])
    kwh_day = ths * kwh_per_ths_day(float(r["efficiency_j_th"]))
    rng = np.random.default_rng(int(seed))
    sigma_m = float(volatility) / np.sqrt(12.0)
    mu_m = (float(drift) - 0.5 * sigma_m**2)
    h = max(1, int(horizon_months))
    n = int(n_paths)
    # paths[t, p]
    p_ret = mu_m + sigma_m * rng.standard_normal((h, n))
    log_p = np.log(price) + np.cumsum(p_ret, axis=0)
    prices = np.exp(log_p)
    dlog = diff_trend + diff_price_beta * p_ret + rng.normal(0.0, diff_shock_vol, size=(h, n))
    subs = np.full((h, n), float(subsidy))
    if 1 <= int(halving_month) <= h:
        hm = int(halving_month) - 1
        dlog[hm] += halving_diff_drop
        subs[hm:] *= 0.5
    log_d = np.log(difficulty) + np.cumsum(dlog, axis=0)
    diffs = np.exp(log_d)
    fees = fee_share * subs
    rev_ths = SECONDS_PER_DAY * HASHES_PER_TH * (subs + fees) * prices * (1.0 - pool_fee) / (diffs * TWO_POW_32)
    margins = ths * rev_ths - kwh_day * float(tariff)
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
    loss_prob = float(np.mean(margins < 0.0))
    return {
        "assumptions": {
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
