"""Offline fictional linear-perpetual funding, denomination and collateral economics.

Not an exchange margin engine, forecast, strategy or execution implementation.
The declared fixed position never changes; funding is discrete and supplied.
"""
from __future__ import annotations

import re
from fractions import Fraction

from quantai.quote_stream.model import NS, bounded_int, clock, exact_fields, identifier, rational

SCHEMA = "quantai.generated-linear-perpetual-economics.v1"
_DECIMAL = re.compile(r"-?(?:0|[1-9][0-9]{0,11})(?:\.[0-9]{1,9})?\Z")


def number(value, *, low=None, high=None):
    if type(value) is not str or not _DECIMAL.fullmatch(value):
        raise ValueError("bounded fixed decimal string required")
    result = Fraction(value)
    if (low is not None and result < low) or (high is not None and result > high):
        raise ValueError("decimal outside declared bound")
    return result


def positive(value):
    result = number(value, low=0)
    if result <= 0:
        raise ValueError("positive value required")
    return result


def quote(row, review, age):
    exact_fields(row, {"value", "source_at", "observed_at"})
    value = positive(row["value"])
    source, observed = clock(row["source_at"])[0], clock(row["observed_at"])[0]
    if not source <= observed <= review:
        raise ValueError("quote was not observable at review")
    if review - source > age:
        return None
    return value


def encoded(values):
    return {key: rational(value) if isinstance(value, Fraction) else value for key, value in values.items()}


def review_economics(data):
    """One fixed fictional account from explicit opening state to review cutoff.

    All monetary values are exact rationals, including nonterminating ratios.
    Contract quote units and USD are different dimensions. No assumed peg.
    """
    exact_fields(data, {"schema", "mode", "opened_at", "review_at", "max_quote_age_seconds",
                        "contract", "quotes", "collateral", "funding", "scenarios"})
    if data["schema"] != SCHEMA or data["mode"] != "generated-research-only":
        raise ValueError("generated research schema required")
    opened, review = clock(data["opened_at"])[0], clock(data["review_at"])[0]
    if not opened < review:
        raise ValueError("review must follow opening")
    age = bounded_int(data["max_quote_age_seconds"], "maximum quote age", 1, 3600) * NS
    contract = exact_fields(data["contract"], {"id", "quote_asset", "signed_contracts", "base_units_per_contract",
                                             "entry_price", "opening_quote_cash", "quote_cash_haircut",
                                             "maintenance_fraction"})
    identifier(contract["id"])
    symbol = identifier(contract["quote_asset"])
    if symbol == "USD":
        raise ValueError("this profile requires a separately quoted synthetic token denomination")
    quantity = number(contract["signed_contracts"])
    if quantity == 0 or quantity.denominator != 1:
        raise ValueError("nonzero integer signed contract count required")
    units = quantity * positive(contract["base_units_per_contract"])
    entry = positive(contract["entry_price"])
    cash = number(contract["opening_quote_cash"], low=0)
    cash_haircut = number(contract["quote_cash_haircut"], low=0, high=1)
    maintenance = positive(contract["maintenance_fraction"])
    if maintenance > 1:
        raise ValueError("maintenance fraction exceeds one")
    quotes = exact_fields(data["quotes"], {"mark", "index", "last", "quote_usd"})
    prices = {key: quote(row, review, age) for key, row in quotes.items()}
    missing = [f"stale_{key}" for key, value in prices.items() if value is None]
    collateral = data["collateral"]
    if type(collateral) is not list or len(collateral) > 8:
        raise ValueError("bounded distinct additional collateral assets required")
    collateral_values = []
    seen = {symbol}
    for row in collateral:
        exact_fields(row, {"asset", "units", "haircut", "usd_mark"})
        asset = identifier(row["asset"])
        if asset in seen:
            raise ValueError("duplicate collateral or quote cash double count")
        seen.add(asset)
        amount = positive(row["units"])
        haircut = number(row["haircut"], low=0, high=1)
        mark = quote(row["usd_mark"], review, age)
        if mark is None:
            missing.append(f"stale_collateral_{asset}")
        collateral_values.append((asset, amount, haircut, mark))

    funding = exact_fields(data["funding"], {"coverage", "expected_event_times", "observations"})
    if funding["coverage"] not in {"complete_generated_scope", "partial_generated_scope"}:
        raise ValueError("explicit fictional funding coverage required")
    expected = funding["expected_event_times"]
    observations = funding["observations"]
    if type(expected) is not list or type(observations) is not list or len(expected) > 256 or len(observations) > 256:
        raise ValueError("bounded funding schedule and observations required")
    times = [clock(at)[0] for at in expected]
    if times != sorted(set(times)) or any(not opened < at <= review for at in times):
        raise ValueError("invalid or duplicate expected funding event time")
    funding_rows = []
    witnessed = set()
    total_funding = Fraction(0)
    for row in observations:
        exact_fields(row, {"event_at", "observed_at", "reference_mark", "interval_rate", "settlement_quote_cash"})
        at, observed = clock(row["event_at"])[0], clock(row["observed_at"])[0]
        if at not in times or at in witnessed or not at <= observed <= review:
            raise ValueError("unexpected, duplicate or unobservable funding event")
        witnessed.add(at)
        rate = number(row["interval_rate"], low=-1, high=1)
        mark = positive(row["reference_mark"])
        modeled = -units * mark * rate
        supplied = row["settlement_quote_cash"]
        settled = number(supplied) if supplied is not None else None
        if settled is None:
            missing.append(f"unsettled_funding_{row['event_at']}")
        elif settled != modeled:
            missing.append(f"discrepant_funding_{row['event_at']}")
        else:
            total_funding += settled
        funding_rows.append(encoded({"event_at": row["event_at"], "interval_rate": rate, "reference_mark": mark,
                                     "modeled_quote_cash": modeled,
                                     "supplied_quote_cash": rational(settled) if settled is not None else None,
                                     "reconciled": settled == modeled}))
    if funding["coverage"] != "complete_generated_scope" or witnessed != set(times):
        missing.append("funding_schedule_incomplete")

    scenarios = data["scenarios"]
    if type(scenarios) is not list or not 1 <= len(scenarios) <= 16:
        raise ValueError("bounded hypothetical scenarios required")
    specifications = []
    ids = {"current"}
    for row in scenarios:
        exact_fields(row, {"id", "mark_factor", "quote_usd_factor", "collateral_usd_factors"})
        scenario_id = identifier(row["id"])
        if scenario_id in ids:
            raise ValueError("duplicate scenario identifier")
        ids.add(scenario_id)
        factors = row["collateral_usd_factors"]
        exact_fields(factors, {a for a, *_ in collateral_values})
        specifications.append((scenario_id, positive(row["mark_factor"]), positive(row["quote_usd_factor"]),
                               {asset: positive(value) for asset, value in factors.items()}))

    out = {"schema": SCHEMA, "mode": data["mode"], "contract_id": contract["id"], "quote_asset": symbol,
           "base_units_signed": rational(units), "funding_events": funding_rows, "funding_expected": len(times),
           "funding_observed": len(witnessed), "complete_economic_scope": not missing, "withheld_reasons": missing,
           "current": None, "scenarios": [], "execution_authorized": False,
           "limitations": ["fixed linear contracts only; no actual exchange rulebook or account",
                           "discrete funding claims, not predicted rates or cash before settlement",
                           "no auto-liquidation, no tiered margin, cross-margin or bankruptcy/insurance rules",
                           "scenario margin shortfall is conditional arithmetic, not liquidation price or executable mark",
                           "all inputs fictional, source rights and actual market calibration unestablished"]}
    if missing:
        return out

    mark, index, last, fx = (prices[key] for key in ("mark", "index", "last", "quote_usd"))
    quote_cash = cash + total_funding

    def state(name, marked_price, usd_per_quote, factors):
        pnl_quote = units * (marked_price - entry)
        pnl_usd = pnl_quote * usd_per_quote
        cash_usd = quote_cash * usd_per_quote
        # Haircuts reduce positive eligible balances, never reduce a liability.
        eligible_cash = cash_usd - max(cash_usd, 0) * cash_haircut
        collateral_usd = Fraction(0)
        eligible_collateral = Fraction(0)
        collateral_rows = []
        for asset, amount, haircut, usd_mark in collateral_values:
            fair = amount * usd_mark * factors[asset]
            eligible = fair * (1 - haircut)
            collateral_usd += fair
            eligible_collateral += eligible
            collateral_rows.append(encoded({"asset": asset, "fair_usd": fair, "eligible_usd": eligible}))
        fair_equity = cash_usd + collateral_usd + pnl_usd
        eligible_equity = eligible_cash + eligible_collateral + pnl_usd
        notional = abs(units) * marked_price * usd_per_quote
        requirement = maintenance * notional
        surplus = eligible_equity - requirement
        return encoded({"id": name, "mark_quote": marked_price, "usd_per_quote": usd_per_quote,
                        "funding_settled_quote": total_funding, "quote_cash": quote_cash,
                        "unrealized_pnl_quote": pnl_quote, "unrealized_pnl_usd": pnl_usd,
                        "cash_usd": cash_usd, "eligible_cash_usd": eligible_cash,
                        "collateral_fair_usd": collateral_usd, "eligible_collateral_usd": eligible_collateral,
                        "fair_equity_usd": fair_equity, "eligible_equity_usd": eligible_equity,
                        "absolute_notional_usd": notional, "modeled_maintenance_usd": requirement,
                        "modeled_surplus_usd": surplus, "modeled_margin_shortfall_usd": max(-surplus, Fraction(0)),
                        "below_stipulated_requirement": surplus < 0, "collateral": collateral_rows})

    out["current"] = state("current", mark, fx, {asset: Fraction(1) for asset, *_ in collateral_values})
    out["current"].update(encoded({"index_quote": index, "last_quote": last,
                                    "mark_index_relative_basis": (mark - index) / index,
                                    "last_mark_relative_basis": (last - mark) / mark}))
    for name, mark_factor, fx_factor, factors in specifications:
        out["scenarios"].append(state(name, mark * mark_factor, fx * fx_factor, factors))
    return out
