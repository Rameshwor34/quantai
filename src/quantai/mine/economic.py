"""Educational daily mining cash-flow accounting, separate from market forecasts.

Rates are caller-supplied *hypothetical* USD/TH/s/day rewards, fixed at each day's
start. No market fitting, live mining, taxes, financing, resale or investment advice.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from numbers import Real

import numpy as np

from quantai.mine.rigs import get_rig

MAX_CELLS = 1_000_000
MAX_DAYS = 3660
MAX_PATHS = 10_000


def _number(name, value, lo=0., hi=1e9) -> float:
    if isinstance(value, (bool, np.bool_)) or not isinstance(value, Real):
        raise ValueError(f"{name} must be a real number")
    try:
        v = float(value)
    except OverflowError as exc:
        raise ValueError(f"{name} outside finite scenario range") from exc
    if not np.isfinite(v) or not lo <= v <= hi:
        raise ValueError(f"{name} outside finite scenario range")
    return v


def _days(start: date, count: int) -> tuple[date, ...]:
    if type(start) is not date or type(count) is not int or not 1 <= count <= MAX_DAYS:
        raise ValueError("start must be a date and days within the scenario limit")
    try:
        return tuple(start + timedelta(days=i) for i in range(count))
    except OverflowError as exc:
        raise ValueError("scenario dates exceed calendar bounds") from exc


@dataclass(frozen=True)
class TariffChange:
    effective: date
    usd_kwh: float


@dataclass(frozen=True)
class Maintenance:
    day: date
    unavailable_fraction: float = 1.
    cost_usd: float = 0.


@dataclass(frozen=True)
class EconomicScenario:
    rig: str = "s21_pro"
    uptime: float = 1.
    auxiliary_active_fraction: float = 0.
    standby_fraction: float = 0.
    fixed_usd_day: float = 0.
    tariff: tuple[TariffChange, ...] = field(default_factory=tuple)
    maintenance: tuple[Maintenance, ...] = field(default_factory=tuple)
    daily_hashrate_retention: float = 1.
    daily_efficiency_multiplier: float = 1.
    capex_usd: float = 0.
    opening_cash_usd: float = 0.
    annual_discount_rate: float = 0.


def _schedule(days: tuple[date, ...], scenario: EconomicScenario) -> tuple[np.ndarray, ...]:
    tariff = scenario.tariff
    if (not isinstance(tariff, tuple) or not tariff
            or any(not isinstance(row, TariffChange) or type(row.effective) is not date for row in tariff)):
        raise ValueError("tariff needs dated TariffChange entries")
    effective = [row.effective for row in tariff]
    if effective[0] != days[0] or any(a >= b for a, b in zip(effective, effective[1:])) or effective[-1] > days[-1]:
        raise ValueError("tariff must start on first day, then strictly increase within horizon")
    rates = [_number("tariff", row.usd_kwh, hi=10.) for row in tariff]
    lookup = dict(zip(effective, rates, strict=True))
    prices = np.empty(len(days))
    rate = rates[0]
    for i, day in enumerate(days):
        rate = lookup.get(day, rate)
        prices[i] = rate

    if not isinstance(scenario.maintenance, tuple):
        raise ValueError("maintenance must be a tuple of dated events")
    outages = np.zeros(len(days))
    payments = np.zeros(len(days))
    seen = set()
    for row in scenario.maintenance:
        if (not isinstance(row, Maintenance) or type(row.day) is not date
                or row.day in seen or not days[0] <= row.day <= days[-1]):
            raise ValueError("maintenance dates must be unique and within horizon")
        seen.add(row.day)
        i = (row.day - days[0]).days
        outages[i] = _number("unavailable fraction", row.unavailable_fraction, hi=1.)
        payments[i] = _number("maintenance cost", row.cost_usd)
    return prices, outages, payments


@dataclass(frozen=True)
class EconomicLedger:
    days: tuple[date, ...]
    scenario: EconomicScenario
    revenue: np.ndarray  # day x independent hypothetical path
    active_hashrate_ths: np.ndarray  # day, time-weighted
    effective_efficiency_j_th: np.ndarray
    energy_kwh: np.ndarray  # day, includes active and standby
    tariff_usd_kwh: np.ndarray
    electricity_cost: np.ndarray
    operating_cost: np.ndarray  # all start-of-day cash payments
    daily_net: np.ndarray
    opening_balance_after_costs: np.ndarray
    closing_balance: np.ndarray
    discounted_npv: np.ndarray
    first_payback_day: tuple[date | None, ...]
    first_liquidity_shortfall: tuple[date | None, ...]


def daily_ledger(start: date, reward_usd_ths_day: np.ndarray, scenario: EconomicScenario) -> EconomicLedger:
    """Account for fixed daily reward scenarios; costs at open, revenue at close.

    Hashrate decays by calendar day; J/TH increases by calendar day. Maintenance
    derates available active time without resetting either aging process.
    Standby consumes a fixed fraction of the aged full-load rig power when idle.
    Opening cash is a liquidity reserve, not project revenue. Upfront capex is
    optional and taxes/financing/resale are excluded. A liquidity shortfall is
    marked but does not terminate the hypothetical accounting ledger.
    """
    if not isinstance(scenario, EconomicScenario):
        raise ValueError("scenario must be an EconomicScenario")
    raw = np.asarray(reward_usd_ths_day)
    if (raw.ndim != 2 or raw.dtype.kind not in "fiu" or not raw.size
            or raw.shape[0] > MAX_DAYS or raw.shape[1] > MAX_PATHS or raw.size > MAX_CELLS):
        raise ValueError("reward matrix must be bounded numeric day x path data")
    rewards = raw.astype(float)
    if not np.isfinite(rewards).all() or (rewards < 0).any() or (rewards > 1e6).any():
        raise ValueError("hypothetical rewards must be finite and nonnegative")
    days = _days(start, rewards.shape[0])
    if not isinstance(scenario.rig, str):
        raise ValueError("rig must be a named preset")
    rig = get_rig(scenario.rig)
    uptime = _number("uptime", scenario.uptime, hi=1.)
    aux = _number("auxiliary active fraction", scenario.auxiliary_active_fraction, hi=4.)
    standby = _number("standby fraction", scenario.standby_fraction, hi=1.)
    fixed = _number("fixed USD/day", scenario.fixed_usd_day)
    retention = _number("hashrate retention", scenario.daily_hashrate_retention, lo=0.9, hi=1.)
    efficiency_growth = _number("efficiency multiplier", scenario.daily_efficiency_multiplier, lo=1., hi=1.01)
    capex = _number("capex", scenario.capex_usd)
    cash = _number("opening cash", scenario.opening_cash_usd)
    discount = _number("annual discount rate", scenario.annual_discount_rate, lo=0., hi=1.)
    tariff, outage, maintenance = _schedule(days, scenario)
    age = np.arange(len(days))
    ths = float(rig["hashrate_ths"]) * retention ** age
    efficiency = float(rig["efficiency_j_th"]) * efficiency_growth ** age
    active = uptime * (1. - outage)
    active_ths = ths * active
    # W = TH/s * J/TH; kWh/day = W * 24/1000.
    full_kwh = ths * efficiency * 0.024
    kwh = full_kwh * (active * (1. + aux) + (1. - active) * standby)
    electric = kwh * tariff
    costs = electric + fixed + maintenance
    revenue = active_ths[:, None] * rewards
    net = revenue - costs[:, None]
    cumulative = np.cumsum(net, axis=0)
    close = cash - capex + cumulative
    prior = np.vstack((np.full((1, rewards.shape[1]), cash - capex), close[:-1]))
    after_cost = prior - costs[:, None]
    start_discount = (1. + discount) ** (-age / 365.)
    end_discount = (1. + discount) ** (-(age + 1.) / 365.)
    npv = -capex + (revenue * end_discount[:, None] - costs[:, None] * start_discount[:, None]).sum(axis=0)
    if not all(np.isfinite(a).all() for a in (revenue, kwh, costs, net, close, after_cost, npv)):
        raise ValueError("economic ledger exceeds representable numeric range")

    def first(mask):
        return tuple(days[int(np.argmax(mask[:, p]))] if mask[:, p].any() else None
                     for p in range(mask.shape[1]))

    payback = first(cumulative >= capex) if capex else (None,) * rewards.shape[1]
    shortfall = first(after_cost < 0.)
    return EconomicLedger(days, scenario, revenue, active_ths, efficiency, kwh, tariff, electric, costs,
                          net, after_cost, close, npv, payback, shortfall)


def _summary(values: np.ndarray) -> dict:
    n = len(values)
    return {
        "mean": float(values.mean()),
        "mc_standard_error": float(np.std(values, ddof=1) / np.sqrt(n)) if n > 1 else None,
        "p10": float(np.quantile(values, 0.1)), "p50": float(np.quantile(values, 0.5)),
        "p90": float(np.quantile(values, 0.9)),
    }


def summarize_ledger(ledger: EconomicLedger) -> dict:
    n = ledger.revenue.shape[1]
    payback = np.array([d is not None for d in ledger.first_payback_day])
    shortfall = np.array([d is not None for d in ledger.first_liquidity_shortfall])
    return {
        "n_paths": n, "days": len(ledger.days),
        "npv_usd": _summary(ledger.discounted_npv),
        "net_operating_cash_usd": _summary(ledger.daily_net.sum(axis=0)),
        "liquidity_shortfall": _summary(shortfall.astype(float)),
        "payback": {
            "defined": ledger.scenario.capex_usd > 0,
            "recovered_count": int(payback.sum()) if ledger.scenario.capex_usd > 0 else None,
            "right_censored_count": int((~payback).sum()) if ledger.scenario.capex_usd > 0 else None,
            "recovered_fraction": float(payback.mean()) if ledger.scenario.capex_usd > 0 else None,
        },
        "assumptions": {
            "rig": ledger.scenario.rig, "start": ledger.days[0].isoformat(), "end": ledger.days[-1].isoformat(),
            "capex_usd": ledger.scenario.capex_usd, "opening_cash_usd": ledger.scenario.opening_cash_usd,
            "annual_discount_rate": ledger.scenario.annual_discount_rate,
            "cash_timing": "capital at inception, operating costs at day open, reward at day close",
            "excluded": "taxes, financing, resale, unmodelled capital expenditures",
            "shortfall": "negative cash after start-of-day costs; ledger continues after breach",
            "payback": "first undiscounted end-of-day cumulative net operating cash >= upfront capex",
        },
        "note": "Hypothetical paths; MC error assumes independent path columns. No empirical confidence or financial advice.",
    }


def paired_scenarios(start: date, reward_usd_ths_day: np.ndarray,
                     baseline: EconomicScenario, variant: EconomicScenario) -> dict:
    """Use identical hypothetical reward paths for both scenarios; compare within path."""
    old = daily_ledger(start, reward_usd_ths_day, baseline)
    new = daily_ledger(start, reward_usd_ths_day, variant)
    shortfall_old = np.array([d is not None for d in old.first_liquidity_shortfall], dtype=float)
    shortfall_new = np.array([d is not None for d in new.first_liquidity_shortfall], dtype=float)
    return {
        "baseline": summarize_ledger(old), "variant": summarize_ledger(new),
        "paired_npv_delta_usd": _summary(new.discounted_npv - old.discounted_npv),
        "paired_liquidity_shortfall_delta": _summary(shortfall_new - shortfall_old),
        "scope": "Same hypothetical reward path columns, paired differences; MC error is conditional, not market uncertainty.",
    }


def synthetic_reward_witness(*, days: int = 90, paths: int = 128, seed: int = 42,
                             initial_rate: float = 0.12, daily_log_sigma: float = 0.02) -> np.ndarray:
    """Seeded illustrative reward-rate paths, NOT a BTC price or difficulty forecast."""
    if (type(days) is not int or type(paths) is not int or type(seed) is not int or days < 1 or paths < 1
            or days > MAX_DAYS or paths > MAX_PATHS or days * paths > MAX_CELLS or not 0 <= seed <= 2**32 - 1):
        raise ValueError("synthetic witness exceeds scenario limits")
    initial = _number("initial reward rate", initial_rate, hi=100.)
    sigma = _number("daily log sigma", daily_log_sigma, hi=0.1)
    rng = np.random.default_rng(seed)
    innovations = rng.standard_normal((days, paths))
    # Day one uses the known initial rate; subsequent days use synthetic shocks.
    increments = -0.5 * sigma**2 + sigma * innovations
    increments[0] = 0.
    values = initial * np.exp(np.cumsum(increments, axis=0))
    if not np.isfinite(values).all() or (values > 1e6).any():
        raise ValueError("synthetic witness exceeded reward range")
    return values
