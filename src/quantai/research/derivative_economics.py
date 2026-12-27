"""Conditional FX forward and option valuation with explicit modeled assumptions.

This is research arithmetic, not an executable quote or trading advice.
All prices and quotes are stipulated, never presented as market observations.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from datetime import date

from quantai.multicurrency.model import clock, code, symbol


def fields(value, names, label):
    if type(value) is not dict or set(value) != set(names):
        raise ValueError(f"{label}: exact named fields required")


def number(value, label, low, high):
    if type(value) not in {int, float} or not math.isfinite(value) or not low <= value <= high:
        raise ValueError(f"{label}: finite number in [{low}, {high}] required")
    return float(value)


def integer(value, label, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"{label}: bounded integer in [{low}, {high}] required")
    return value


def day(value):
    if type(value) is not str:
        raise ValueError("canonical ISO date required")
    result = date.fromisoformat(value)
    if result.isoformat() != value:
        raise ValueError("canonical ISO date required")
    return result


def maturity_days(as_of, end):
    duration = (day(end) - day(as_of)).days
    if not 1 <= duration <= 3653:
        raise ValueError("positive modeled horizon at most 3653 days required")
    return duration


def sequence(value, label, low, high):
    if type(value) is not list or not low <= len(value) <= high:
        raise ValueError(f"{label}: bounded list required")
    return value


def cdf(x):
    return 0.5 * math.erfc(-x / math.sqrt(2))


def pdf(x):
    return math.exp(-0.5 * x * x) / math.sqrt(2 * math.pi)


@dataclass(frozen=True)
class Option:
    instrument: str
    underlying: str
    currency: str
    style: str
    kind: str
    as_of: str
    expiration: str
    spot: float
    strike: float
    rate_bp: float
    dividend_bp: float
    volatility: float
    contracts: int
    units_per_contract: int

    def __post_init__(self):
        symbol(self.instrument)
        symbol(self.underlying)
        code(self.currency)
        if self.style not in ("european", "american") or self.kind not in ("call", "put"):
            raise ValueError("explicit option style and payoff required")
        maturity_days(self.as_of, self.expiration)
        number(self.spot, "spot", 0.000001, 10**9)
        number(self.strike, "strike", 0.000001, 10**9)
        number(self.rate_bp, "annual continuous rate bp", -5000, 10000)
        number(self.dividend_bp, "annual continuous dividend bp", 0, 10000)
        number(self.volatility, "annual volatility fraction", 0.0001, 3)
        integer(self.contracts, "signed contracts", -10000, 10000)
        integer(self.units_per_contract, "underlying units per contract", 1, 10**6)
        if self.contracts == 0:
            raise ValueError("nonzero modeled position required")

    @classmethod
    def parse(cls, obj):
        fields(obj, cls.__dataclass_fields__, "option")
        return cls(**obj)

    @property
    def days(self):
        return maturity_days(self.as_of, self.expiration)

    @property
    def years(self):
        return self.days / 365

    @property
    def r(self):
        return self.rate_bp / 10000

    @property
    def q(self):
        return self.dividend_bp / 10000

    @property
    def scale(self):
        return self.contracts * self.units_per_contract


def european_bounds(option):
    """Frictionless European bounds under continuous dividend and rate."""
    spot_pv = option.spot * math.exp(-option.q * option.years)
    strike_pv = option.strike * math.exp(-option.r * option.years)
    if option.kind == "call":
        return max(0.0, spot_pv - strike_pv), spot_pv
    return max(0.0, strike_pv - spot_pv), strike_pv


def black_scholes(option):
    """European benchmark (also available for an American model comparator).

    Greeks are per underlying unit: delta per spot unit, gamma per squared
    spot unit, vega per volatility percentage point, theta per day of
    time elapsed (keeping expiry fixed), rho per 100 bp rate change.
    """
    s, k, t, r, q, vol = option.spot, option.strike, option.years, option.r, option.q, option.volatility
    root = math.sqrt(t)
    disc_r, disc_q = math.exp(-r * t), math.exp(-q * t)
    d1 = (math.log(s / k) + (r - q + vol * vol / 2) * t) / (vol * root)
    d2 = d1 - vol * root
    vega = s * disc_q * pdf(d1) * root / 100
    gamma = disc_q * pdf(d1) / (s * vol * root)
    decay = -s * disc_q * pdf(d1) * vol / (2 * root)
    if option.kind == "call":
        price = s * disc_q * cdf(d1) - k * disc_r * cdf(d2)
        delta = disc_q * cdf(d1)
        theta = (decay - r * k * disc_r * cdf(d2) + q * s * disc_q * cdf(d1)) / 365
        rho = k * t * disc_r * cdf(d2) / 100
    else:
        price = k * disc_r * cdf(-d2) - s * disc_q * cdf(-d1)
        delta = -disc_q * cdf(-d1)
        theta = (decay + r * k * disc_r * cdf(-d2) - q * s * disc_q * cdf(-d1)) / 365
        rho = -k * t * disc_r * cdf(-d2) / 100
    lower, upper = european_bounds(option)
    tol = 1e-10 * max(s, k, upper, 1)
    if price < lower - tol or price > upper + tol:
        raise ArithmeticError("European premium violates price bounds")
    # Only round floating noise at bounds; never clip a material violation.
    return {
        "price": max(lower, min(upper, price)),
        "delta": delta,
        "gamma": gamma,
        "vega_per_vol_percentage_point": vega,
        "theta_per_day": theta,
        "rho_per_100bp": rho,
        "no_arbitrage_lower": lower,
        "no_arbitrage_upper": upper,
    }


def crr_prices(option, steps):
    """CRR European/American comparison on exactly the same finite tree."""
    n = integer(steps, "tree steps", 25, 800)
    dt = option.years / n
    log_u = option.volatility * math.sqrt(dt)
    u, d = math.exp(log_u), math.exp(-log_u)
    p = (math.exp((option.r - option.q) * dt) - d) / (u - d)
    if not 0 < p < 1:
        raise ValueError("CRR probability outside (0,1); model grid unsupported")
    disc = math.exp(-option.r * dt)
    sign = 1 if option.kind == "call" else -1
    vals = [
        max(0.0, sign * (option.spot * math.exp((2 * j - n) * log_u) - option.strike)) for j in range(n + 1)
    ]
    europe = vals.copy()
    for i in range(n - 1, -1, -1):
        for j in range(i + 1):
            euro = disc * (p * europe[j + 1] + (1 - p) * europe[j])
            continuation = disc * (p * vals[j + 1] + (1 - p) * vals[j])
            exercise = max(0.0, sign * (option.spot * math.exp((2 * j - i) * log_u) - option.strike))
            europe[j] = euro
            vals[j] = max(continuation, exercise)
    if vals[0] + 1e-10 * max(1, vals[0]) < europe[0]:
        raise ArithmeticError("American same-tree premium below European")
    return {
        "steps": n,
        "risk_neutral_probability": p,
        "european_tree_price": europe[0],
        "american_tree_price": vals[0],
        "early_exercise_premium_same_tree": vals[0] - europe[0],
    }


def implied_vol(option, target):
    """European implied volatility only, bounded solver, no extrapolation."""
    if option.style != "european":
        return None
    lo, hi = 0.0001, 3.0
    p_lo = black_scholes(replace(option, volatility=lo))["price"]
    p_hi = black_scholes(replace(option, volatility=hi))["price"]
    tol = 1e-12 * max(1, option.spot, option.strike)
    if not p_lo + tol < target < p_hi - tol:
        return None
    for _ in range(80):
        mid = (lo + hi) * 0.5
        p = black_scholes(replace(option, volatility=mid))["price"]
        if p < target:
            lo = mid
        else:
            hi = mid
    v = (lo + hi) * 0.5
    p = black_scholes(replace(option, volatility=v))["price"]
    if abs(p - target) > 1e-9 * max(1, target):
        return None
    return v


def option_quote(option, value):
    """Stipulated quote interval, never an executable midpoint or surface."""
    fields(value, {"bid", "ask", "source_at", "observed_at", "evaluation_at", "max_age_seconds"}, "quote")
    bid = number(value["bid"], "bid", 0, 10**9)
    ask = number(value["ask"], "ask", 0, 10**9)
    source, obs, now = (clock(value[k]) for k in ("source_at", "observed_at", "evaluation_at"))
    max_age = integer(value["max_age_seconds"], "quote max age", 1, 86400)
    if bid > ask or not source <= obs <= now or now.date() != day(option.as_of):
        raise ValueError("crossed quote or invalid cutoff chronology")
    age = (now - source).total_seconds()
    result = {
        "scope": "stipulated quote interval, not fillability",
        "quote_age_seconds": age,
        "bid": bid,
        "ask": ask,
        "midpoint_indicative_only": None,
        "implied_vol_bid": None,
        "implied_vol_ask": None,
    }
    if age > max_age:
        return {**result, "status": "withheld_stale_quote"}
    if option.style != "european":
        return {**result, "status": "withheld_european_inversion_not_american"}
    low, high = european_bounds(option)
    if bid < low or ask > high:
        return {**result, "status": "withheld_quote_violates_european_model_bounds"}
    iv_bid, iv_ask = implied_vol(option, bid), implied_vol(option, ask)
    return {
        **result,
        "midpoint_indicative_only": (bid + ask) / 2,
        "implied_vol_bid": iv_bid,
        "implied_vol_ask": iv_ask,
        "status": "conditional_european_iv_interval"
        if iv_bid is not None and iv_ask is not None
        else "withheld_iv_endpoint_outside_bounded_identification",
    }


def option_report(entry):
    fields(entry, {"terms", "tree_steps", "quote", "scenarios"}, "option scenario")
    option = Option.parse(entry["terms"])
    benchmark = black_scholes(option)
    tree = None
    if option.style == "american":
        n = integer(entry["tree_steps"], "tree steps", 25, 400)
        coarse, fine = crr_prices(option, n), crr_prices(option, 2 * n)
        price = fine["american_tree_price"]
        tree = {
            "coarse": coarse,
            "fine": fine,
            "american_fine_minus_coarse": price - coarse["american_tree_price"],
            "european_fine_minus_analytic": fine["european_tree_price"] - benchmark["price"],
        }

        # American sensitivities are model finite differences; price and
        # approximation depend on resolution/exercise boundary.
        def priced(o):
            return crr_prices(o, 2 * n)["american_tree_price"]

        ds = max(option.spot * 0.01, 0.000001)
        # Keep one-sided rate/vol changes away from bounded model endpoints.
        if not 0.0101 <= option.volatility <= 2.99 or not -4990 <= option.rate_bp <= 9990:
            raise ValueError("American risk sensitivity outside interior model parameter range")
        upper, lower = (
            priced(replace(option, spot=option.spot + ds)),
            priced(replace(option, spot=option.spot - ds)),
        )
        vol_up, vol_down = (priced(replace(option, volatility=option.volatility + x)) for x in (0.01, -0.01))
        rho_up, rho_down = (priced(replace(option, rate_bp=option.rate_bp + x)) for x in (10, -10))
        theta = (
            priced(replace(option, as_of=date.fromordinal(day(option.as_of).toordinal() + 1).isoformat()))
            - price
            if option.days > 1
            else None
        )
        greeks = {
            "delta": (upper - lower) / (2 * ds),
            "gamma": (upper + lower - 2 * price) / (ds * ds),
            "vega_per_vol_percentage_point": (vol_up - vol_down) / 2,
            "rho_per_100bp": (rho_up - rho_down) * 5,
            "theta_per_day": theta,
        }
        convention = "CRR finite differences, fine tree; spot +/-1%, vol +/-1 percentage point, rate +/-10 bp"
    else:
        if entry["tree_steps"] is not None:
            raise ValueError("European analytic benchmark has no tree-step setting")
        price = benchmark["price"]
        greeks = {
            k: benchmark[k]
            for k in ("delta", "gamma", "vega_per_vol_percentage_point", "rho_per_100bp", "theta_per_day")
        }
        priced = lambda o: black_scholes(o)["price"]  # noqa: E731
        convention = "analytic continuous Black-Scholes; ACT/365F"
    scenarios = []
    labels = set()
    for s in sequence(entry["scenarios"], "scenarios", 1, 12):
        fields(s, {"label", "spot_return", "vol_change_pp", "rate_change_bp"}, "option stress")
        label = symbol(s["label"])
        if label in labels:
            raise ValueError("duplicate stress label")
        labels.add(label)
        spot_change = number(s["spot_return"], "spot return", -0.9, 2) * option.spot
        vol_change = number(s["vol_change_pp"], "vol change pp", -100, 100)
        rate_change = number(s["rate_change_bp"], "rate change bp", -2000, 2000)
        shifted = replace(
            option,
            spot=option.spot + spot_change,
            volatility=option.volatility + vol_change / 100,
            rate_bp=option.rate_bp + rate_change,
        )
        exact = priced(shifted) - price
        approx = (
            greeks["delta"] * spot_change
            + 0.5 * greeks["gamma"] * spot_change**2
            + greeks["vega_per_vol_percentage_point"] * vol_change
            + greeks["rho_per_100bp"] * rate_change / 100
        )
        scenarios.append(
            {
                "label": label,
                "shifts": s,
                "repriced_per_unit": exact + price,
                "position_exact_change": exact * option.scale,
                "position_delta_gamma_vega_rho_approx": approx * option.scale,
                "position_nonlinear_residual": (exact - approx) * option.scale,
            }
        )
    return {
        "instrument": option.instrument,
        "underlying": option.underlying,
        "currency": option.currency,
        "as_of": option.as_of,
        "spot": option.spot,
        "style": option.style,
        "kind": option.kind,
        "expiration": option.expiration,
        "signed_contracts": option.contracts,
        "units_per_contract": option.units_per_contract,
        "price_per_unit": price,
        "signed_modeled_premium_value": price * option.scale,
        "european_benchmark": benchmark,
        "same_tree_comparison": tree,
        "risk_convention": convention,
        "greeks_per_unit": greeks,
        "position_greeks": {k: v * option.scale if v is not None else None for k, v in greeks.items()},
        "indicative_quote": option_quote(option, entry["quote"]) if entry["quote"] is not None else None,
        "stress": scenarios,
    }


def aggregate_options(entries):
    """Aggregate modeled position exposure only on matching underlying spot/currency/clock."""
    results = []
    baskets = {}
    used = set()
    cost = 0
    for entry in sequence(entries, "option positions", 1, 12):
        if type(entry) is not dict or type(entry.get("terms")) is not dict:
            raise ValueError("option position terms required")
        cost += (entry.get("tree_steps") or 0) ** 2 * (len(entry.get("scenarios") or []) + 8)
        if cost > 3_200_000:
            raise ValueError("bounded tree work budget exceeded")
        result = option_report(entry)
        if result["instrument"] in used:
            raise ValueError("duplicate option instrument identifier")
        used.add(result["instrument"])
        results.append(result)
        key = result["underlying"], result["currency"], result["as_of"]
        baskets.setdefault(key, []).append(result)
    aggregates = []
    for (underlying, currency, as_of), positions in baskets.items():
        if len({row["spot"] for row in positions}) != 1:
            raise ValueError("same underlying, currency and valuation clock require same spot")
        greek_names = positions[0]["position_greeks"].keys()
        g = {
            k: math.fsum(p["position_greeks"][k] for p in positions)
            if all(p["position_greeks"][k] is not None for p in positions)
            else None
            for k in greek_names
        }
        signature = [[s["shifts"] for s in p["stress"]] for p in positions]
        # No assuming simultaneous shocks if distinct scenario specifications.
        stress = (
            [
                {
                    "label": s["label"],
                    "position_exact_change": math.fsum(
                        p["stress"][i]["position_exact_change"] for p in positions
                    ),
                }
                for i, s in enumerate(positions[0]["stress"])
            ]
            if all(s == signature[0] for s in signature)
            else None
        )
        aggregates.append(
            {
                "underlying": underlying,
                "currency": currency,
                "as_of": as_of,
                "signed_modeled_premium_value": math.fsum(
                    p["signed_modeled_premium_value"] for p in positions
                ),
                "position_greeks": g,
                "matched_scenario_exact_change": stress,
            }
        )
    return {
        "positions": results,
        "by_underlying_currency_clock": aggregates,
        "scope": "stipulated model exposures; no surface fitted, executable quote, settlement or real position",
    }


def fx_forward_report(value):
    """Covered-interest-parity illustration and fixed opening-principal hedge.

    Base-per-local quote, rates compounded continuously over ACT/365F.
    Contract sells local notional for base at the stipulated model forward.
    Trading costs are explicitly stipulated terminal base cash debits.
    """
    fields(
        value,
        {
            "base_currency",
            "local_currency",
            "as_of",
            "maturity",
            "opening_spot_base_per_local",
            "base_rate_bp",
            "local_rate_bp",
            "opening_local_principal",
            "hedge_ratio",
            "terminal_scenarios",
        },
        "FX forward",
    )
    base, local = code(value["base_currency"]), code(value["local_currency"])
    if base == local:
        raise ValueError("distinct base and local currencies required")
    t = maturity_days(value["as_of"], value["maturity"]) / 365
    spot = number(value["opening_spot_base_per_local"], "opening spot", 0.000001, 10**6)
    rd = number(value["base_rate_bp"], "base continuous rate bp", -5000, 10000) / 10000
    rf = number(value["local_rate_bp"], "local continuous rate bp", -5000, 10000) / 10000
    principal = number(value["opening_local_principal"], "local principal", 0.01, 10**9)
    ratio = number(value["hedge_ratio"], "fixed opening-principal hedge ratio", 0, 2)
    forward = spot * math.exp((rd - rf) * t)
    base_open = principal * spot
    notional = ratio * principal
    scenarios = []
    labels = set()
    for s in sequence(value["terminal_scenarios"], "terminal scenarios", 1, 20):
        fields(
            s,
            {"label", "terminal_spot_base_per_local", "local_total_return", "terminal_cost_base"},
            "terminal scenario",
        )
        label = symbol(s["label"])
        if label in labels:
            raise ValueError("duplicate terminal scenario")
        labels.add(label)
        ending = number(s["terminal_spot_base_per_local"], "terminal FX", 0.000001, 10**6)
        local_ret = number(s["local_total_return"], "local total return", -1, 20)
        fee = number(s["terminal_cost_base"], "terminal base cost", 0, 10**9)
        asset = principal * (1 + local_ret) * ending
        fx_pnl = principal * (ending - spot)
        local_pnl = principal * spot * local_ret
        interaction = principal * local_ret * (ending - spot)
        carry = notional * (forward - spot)
        offset = notional * (spot - ending)
        payoff = notional * (forward - ending)
        unhedged = asset - base_open
        hedged = unhedged + payoff - fee
        residual = hedged - (local_pnl + fx_pnl + interaction + carry + offset - fee)
        if abs(residual) > 1e-9 * max(1, abs(hedged), abs(asset), abs(payoff), fee, base_open):
            raise ArithmeticError("FX hedge decomposition failed")
        scenarios.append(
            {
                "label": label,
                "terminal_asset_base": asset,
                "local_pnl_at_opening_fx": local_pnl,
                "principal_translation_pnl": fx_pnl,
                "local_return_fx_interaction": interaction,
                "unhedged_base_pnl": unhedged,
                "forward_carry_base": carry,
                "forward_spot_offset_base": offset,
                "forward_terminal_payoff_base": payoff,
                "terminal_cost_base": fee,
                "hedged_base_pnl": hedged,
                "unhedged_base_return": unhedged / base_open,
                "hedged_base_return_net_of_stipulated_cost": hedged / base_open,
                "decomposition_residual_base": residual,
            }
        )
    return {
        "base_currency": base,
        "local_currency": local,
        "act365f_years": t,
        "opening_base_asset": base_open,
        "covered_parity_model_forward_base_per_local": forward,
        "forward_points_base_per_local": forward - spot,
        "sell_local_on_maturity_notional": notional,
        "scenarios": scenarios,
        "scope": "stipulated continuous-rate parity, no executable forward, margin, borrow or realized hedged return",
    }
