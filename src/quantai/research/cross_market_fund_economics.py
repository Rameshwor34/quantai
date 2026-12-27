"""Stipulated cross-market fund, ADR and benchmark holding economics.

Does not acquire quotes, infer corporate actions/taxes, or submit orders.
Explicit reference holding return vs hypothetical executable quote bounds.
"""

from __future__ import annotations

import math

from quantai.multicurrency.model import clock, code, symbol
from quantai.research.derivative_economics import fields, integer, number, sequence


def valuation_mark(raw, label, cut, report):
    fields(raw, {"value", "source_at", "observed_at"}, label)
    value = number(raw["value"], label, 0.000001, 10**12)
    source, observed = clock(raw["source_at"]), clock(raw["observed_at"])
    if not source <= observed <= report or source > cut:
        raise ValueError(f"{label}: invalid source/observation/cutoff chronology")
    return value, source, observed


def quote_mark(raw, label, cut, report):
    if raw is None:
        return None
    fields(raw, {"bid", "ask", "source_at", "observed_at"}, label)
    bid = number(raw["bid"], f"{label} bid", 0.000001, 10**12)
    ask = number(raw["ask"], f"{label} ask", bid, 10**12)
    source, observed = clock(raw["source_at"]), clock(raw["observed_at"])
    if not source <= observed <= report or source > cut:
        raise ValueError(f"{label}: invalid source/observation/cutoff chronology")
    return bid, ask, source, observed


def boundary(raw, cut, report, max_age, same_currency):
    fields(
        raw,
        {
            "session_status",
            "native_close_at",
            "market",
            "nav",
            "fx_reference_base_per_local",
            "market_bid_ask",
            "fx_bid_ask_base_per_local",
        },
        "fund boundary",
    )
    state = raw["session_status"]
    if state not in ("regular_close", "half_day_close", "closed_prior_mark", "halted_prior_mark"):
        raise ValueError("explicit native session status required")
    native = clock(raw["native_close_at"])
    if native > cut:
        raise ValueError("native market close cannot follow comparison cutoff")
    market = valuation_mark(raw["market"], "market", cut, report)
    nav = valuation_mark(raw["nav"], "NAV", cut, report)
    fx = valuation_mark(raw["fx_reference_base_per_local"], "FX reference", cut, report)
    if market[1] != native:
        raise ValueError("market reference mark must match declared native close")
    market_quote = quote_mark(raw["market_bid_ask"], "market quote", cut, report)
    fx_quote = quote_mark(raw["fx_bid_ask_base_per_local"], "FX quote", cut, report)
    if same_currency and (fx[0] != 1 or fx_quote is not None):
        raise ValueError("base-currency fund requires unit FX reference and no FX execution quote")
    source_age = {
        name: (cut - mark[1]).total_seconds() for name, mark in (("market", market), ("nav", nav), ("fx", fx))
    }
    at_cut = {name: mark[1] == cut for name, mark in (("market", market), ("nav", nav), ("fx", fx))}
    known_at_cut = {name: mark[2] <= cut for name, mark in (("market", market), ("nav", nav), ("fx", fx))}
    # Reference mark may be published after valuation cutoff; report is
    # descriptive as-of valuation, not a trading information claim.
    # Common-basket comparison requires exact common source-time boundary.
    # No stale forward fill to align a closed/halted exchange.
    aligned = all(at_cut.values()) and state in ("regular_close", "half_day_close")
    paired_premium = (
        market[1] == nav[1]
        and all(source_age[k] <= max_age for k in ("market", "nav"))
        and state in ("regular_close", "half_day_close")
    )
    quote_reasons = []
    if state not in ("regular_close", "half_day_close"):
        quote_reasons.append("native_session_not_open_at_mark")
    if market_quote is None:
        quote_reasons.append("market_quote_absent")
    else:
        if market_quote[3] > cut:
            quote_reasons.append("market_quote_not_known_at_cutoff")
        if (cut - market_quote[2]).total_seconds() > max_age or market_quote[2] != native:
            quote_reasons.append("market_quote_not_synchronous_native_close")
    if not same_currency:
        if fx_quote is None:
            quote_reasons.append("fx_execution_quote_absent")
        else:
            if fx_quote[3] > cut:
                quote_reasons.append("fx_quote_not_known_at_cutoff")
            if (cut - fx_quote[2]).total_seconds() > max_age or fx_quote[2] != native:
                quote_reasons.append("fx_quote_not_synchronous_native_close")
    # Even if marks are synchronous with one another, quote arithmetic
    # cannot be compared as though an earlier close were a later cutoff.
    if native != cut:
        quote_reasons.append("native_close_not_common_cutoff")
    return {
        "market": market[0],
        "nav": nav[0],
        "fx": fx[0],
        "native": native,
        "aligned": aligned,
        "premium": market[0] / nav[0] - 1 if paired_premium else None,
        "market_quote": market_quote,
        "fx_quote": fx_quote,
        "quote_reasons": quote_reasons,
        "metadata": {
            "session_status": state,
            "source_age_seconds": source_age,
            "source_at_cutoff": at_cut,
            "observed_at_or_before_cutoff": known_at_cut,
            "market_nav_premium_conditional": market[0] / nav[0] - 1 if paired_premium else None,
        },
    }


def fund_report(raw, start, end, report, max_age, base_currency):
    fields(
        raw,
        {
            "instrument",
            "currency",
            "domicile",
            "opening",
            "closing",
            "closing_units_per_opening_unit",
            "distribution_coverage",
            "distributions",
            "entry_fee_base_per_opening_unit",
            "exit_fee_base_per_opening_unit",
        },
        "fund scenario",
    )
    name, currency = symbol(raw["instrument"]), code(raw["currency"])
    domicile = symbol(raw["domicile"])
    same = currency == base_currency
    if raw["distribution_coverage"] != "complete_stipulated_entitlements":
        raise ValueError(
            "complete model-only declared entitlement coverage required; unreported distributions not imputed"
        )
    before = boundary(raw["opening"], start, report, max_age, same)
    after = boundary(raw["closing"], end, report, max_age, same)
    if after["native"] <= before["native"]:
        raise ValueError("positive native holding period required")
    ratio = number(raw["closing_units_per_opening_unit"], "declared unit conversion ratio", 0.000001, 10**6)
    gross_paid = net_paid = gross_pending = net_pending = 0.0
    cash_rows = []
    ids = set()
    late = False
    for cash in sequence(raw["distributions"], "stipulated entitlements", 0, 64):
        fields(
            cash,
            {
                "id",
                "kind",
                "ex_at",
                "pay_at",
                "observed_at",
                "gross_local_per_opening_unit",
                "stipulated_withholding_fraction",
                "stipulated_fee_local_per_opening_unit",
            },
            "fund entitlement",
        )
        id_ = symbol(cash["id"])
        if id_ in ids:
            raise ValueError("duplicate distribution identity")
        ids.add(id_)
        if cash["kind"] not in ("income", "capital_distribution"):
            raise ValueError("explicit distribution type required; no tax inference")
        ex, pay, obs = (clock(cash[k]) for k in ("ex_at", "pay_at", "observed_at"))
        if not before["native"] < ex <= after["native"] or pay < ex or obs > report:
            raise ValueError("distribution must be within native entitlement horizon and known by report")
        gross = number(cash["gross_local_per_opening_unit"], "gross entitlement", 0, 10**9)
        withholding = gross * number(cash["stipulated_withholding_fraction"], "stipulated withholding", 0, 1)
        fee = number(
            cash["stipulated_fee_local_per_opening_unit"],
            "stipulated entitlement fee",
            0,
            gross - withholding,
        )
        net = gross - withholding - fee
        settled = pay <= after["native"] and obs <= after["native"]
        late |= obs > after["native"]
        if settled:
            gross_paid += gross
            net_paid += net
        else:
            gross_pending += gross
            net_pending += net
        cash_rows.append(
            {
                "id": id_,
                "kind": cash["kind"],
                "entitlement_gross_local": gross,
                "stipulated_withholding_local": withholding,
                "stipulated_fee_local": fee,
                "net_local": net,
                "payment_due_by_close": pay <= after["native"],
                "observed_by_native_close": obs <= after["native"],
                "counted_as_model_settled": settled,
            }
        )
    gross = gross_paid + gross_pending
    net = net_paid + net_pending
    m0, m1, n0, n1 = before["market"], after["market"] * ratio, before["nav"], after["nav"] * ratio
    paired_nav_horizon = before["premium"] is not None and after["premium"] is not None
    local = {
        "market_price_return": m1 / m0 - 1,
        "nav_price_return": n1 / n0 - 1 if paired_nav_horizon else None,
        "market_gross_accrued_holding_return": (m1 + gross) / m0 - 1,
        "nav_gross_accrued_holding_return": (n1 + gross) / n0 - 1 if paired_nav_horizon else None,
        "market_net_accrued_holding_return": (m1 + net) / m0 - 1,
    }
    premium = None
    if before["premium"] is not None and after["premium"] is not None:
        # exact ratio attribution of market-price vs NAV-price return
        premium_growth = (1 + after["premium"]) / (1 + before["premium"])
        price_residual = m1 / m0 - (n1 / n0) * premium_growth
        if abs(price_residual) > 1e-10 * max(1, m1 / m0):
            raise ArithmeticError("fund NAV/premium price-return identity failed")
        gross_gap = local["market_gross_accrued_holding_return"] - local["nav_gross_accrued_holding_return"]
        price_gap = (n1 / n0) * (premium_growth - 1)
        distribution_gap = gross * (1 / m0 - 1 / n0)
        premium = {
            "opening": before["premium"],
            "closing": after["premium"],
            "gross_price_factor_from_nav_and_premium": (n1 / n0) * premium_growth,
            "price_factor_residual": price_residual,
            "gross_market_minus_nav_holding_return": gross_gap,
            "premium_price_return_gap": price_gap,
            "distribution_denominator_gap": distribution_gap,
            "gross_gap_reconciliation_residual": gross_gap - price_gap - distribution_gap,
        }
    common = None
    if before["aligned"] and after["aligned"] and not late:
        f0, f1 = before["fx"], after["fx"]
        common = {
            "nav_gross_base_return": (n1 + gross) * f1 / (n0 * f0) - 1,
            "market_gross_base_return": (m1 + gross) * f1 / (m0 * f0) - 1,
            "market_net_accrued_base_return": (m1 + net) * f1 / (m0 * f0) - 1,
            "market_net_settled_cash_only_base_return": (m1 + net_paid) * f1 / (m0 * f0) - 1,
        }
    # An entry/exit quote is a model acquisition/disposal bound at
    # stated price. No fill, slippage, custody or entitlement reality.
    entry_fee = number(raw["entry_fee_base_per_opening_unit"], "entry fee", 0, 10**9)
    exit_fee = number(raw["exit_fee_base_per_opening_unit"], "exit fee", 0, 10**9)
    reasons = [f"opening:{r}" for r in before["quote_reasons"]] + [
        f"closing:{r}" for r in after["quote_reasons"]
    ]
    if late:
        reasons.append("late_entitlement_evidence")
    hypothetical = None
    if not reasons:
        q0, q1 = before["market_quote"], after["market_quote"]
        x0 = 1 if same else before["fx_quote"][1]
        x1 = 1 if same else after["fx_quote"][0]
        opening = q0[1] * x0 + entry_fee
        ending = (ratio * q1[0] + net_paid) * x1 - exit_fee
        if ending < 0:
            reasons.append("negative_stipulated_net_sale_proceeds")
        else:
            hypothetical = {
                "entry_ask_and_fee_base": opening,
                "quoted_exit_bid_and_paid_distributions_net_base": ending,
                "unpaid_net_entitlement_nondiscounted_base_reference": net_pending * after["fx"],
                "settled_cash_only_return": ending / opening - 1,
                "complete_quote_based_holding_return": ending / opening - 1 if not gross_pending else None,
                "scope": "stipulated bid/ask and explicit fees/paid cash only; no executed position",
            }
    return {
        "instrument": name,
        "currency": currency,
        "domicile_label_not_tax_advice": domicile,
        "native_opening_close": before["native"].isoformat(),
        "native_ending_close": after["native"].isoformat(),
        "common_cutoff_opening": before["metadata"],
        "common_cutoff_closing": after["metadata"],
        "native_reference_holding_returns": local,
        "conditional_nav_market_attribution": premium,
        "matched_common_cutoff_base_returns": common,
        "distribution_accounting": {
            "gross_paid_local": gross_paid,
            "gross_pending_local": gross_pending,
            "net_paid_local": net_paid,
            "net_pending_local": net_pending,
            "late_observed_entitlement": late,
            "events": cash_rows,
            "accrued_scope": "undiscounted supplied entitlements retained in local currency to closing mark; not reinvested",
        },
        "hypothetical_bid_ask_accounting": hypothetical,
        "quote_withholding_reasons": reasons,
        "common_return_scope": "reference marks only; not guaranteed same information set or executable price",
        "scope": "stipulated holdings and supplied distribution completeness; no investor account, fund history, expenses inferred or tax law",
    }


def adr_report(raw, end, report, max_age):
    fields(
        raw,
        {
            "instrument",
            "home_underlying",
            "adr_currency",
            "home_currency",
            "ratio_numerator",
            "ratio_denominator",
            "ratio_effective_at",
            "ratio_observed_at",
            "adr_mark",
            "home_mark",
            "fx_reference_adr_per_home",
        },
        "ADR comparison",
    )
    name, home = symbol(raw["instrument"]), symbol(raw["home_underlying"])
    adr_currency, home_currency = code(raw["adr_currency"]), code(raw["home_currency"])
    if adr_currency == home_currency:
        raise ValueError("distinct home/ADR currency scenario required")
    effective, observed = clock(raw["ratio_effective_at"]), clock(raw["ratio_observed_at"])
    if effective > end or observed > report:
        raise ValueError("ratio cannot be effective after cutoff or observed after report")
    numerator = integer(raw["ratio_numerator"], "home shares numerator", 1, 100000)
    denominator = integer(raw["ratio_denominator"], "home shares denominator", 1, 100000)
    ratio = numerator / denominator
    a = valuation_mark(raw["adr_mark"], "ADR mark", end, report)
    h = valuation_mark(raw["home_mark"], "home share mark", end, report)
    f = valuation_mark(raw["fx_reference_adr_per_home"], "ADR per home FX", end, report)
    ages = [(end - mark[1]).total_seconds() for mark in (a, h, f)]
    # A common *source time* and ratio known by cutoff are required.
    # Do not infer parity or arbitrage from foreign closing marks.
    eligible = (
        all(mark[1] == end and mark[2] <= end for mark in (a, h, f))
        and max(ages) <= max_age
        and observed <= end
    )
    ref = h[0] * ratio * f[0] if eligible else None
    return {
        "instrument": name,
        "home_underlying": home,
        "adr_currency": adr_currency,
        "home_currency": home_currency,
        "home_shares_per_adr": [numerator, denominator],
        "source_ages_seconds": ages,
        "status": "conditional_synchronous_reference"
        if eligible
        else "withheld_asynchronous_or_late_reference",
        "implied_home_share_bundle_in_adr_currency": ref,
        "adr_reference_premium": a[0] / ref - 1 if ref is not None else None,
        "scope": "stipulated conversion ratio and indicative FX; not fungibility, arbitrage, depositary/tax or actual trade",
    }


def benchmark_cash(raw, start, end):
    fields(raw, {"instrument", "annual_simple_rate_bp", "day_count", "restriction"}, "benchmark cash")
    name = symbol(raw["instrument"])
    rate = number(raw["annual_simple_rate_bp"], "cash rate bp", -5000, 10000) / 10000
    basis = raw["day_count"]
    if basis not in ("ACT/360", "ACT/365F"):
        raise ValueError("explicit ACT/360 or ACT/365F cash day count required")
    restriction = raw["restriction"]
    if restriction not in ("unrestricted", "restricted_or_unknown"):
        raise ValueError("explicit cash access restriction required")
    t = (end - start).total_seconds() / 86400 / (360 if basis == "ACT/360" else 365)
    ret = rate * t if restriction == "unrestricted" else None
    if ret is not None and ret <= -1:
        raise ValueError("cash simple accrual would lose principal")
    return {
        "instrument": name,
        "day_count": basis,
        "accrual_years": t,
        "restriction": restriction,
        "stipulated_base_cash_return": ret,
        "scope": "simple model cash accrual, not actual accessible rate",
    }


def benchmark_report(raw, funds, cash):
    fields(raw, {"components", "allocation_policy"}, "reference benchmark")
    if raw["allocation_policy"] != "fixed_opening_weights_no_intraperiod_rebalance":
        raise ValueError("explicit fixed opening weight policy required")
    weight_sum = 0
    fund_measures = set()
    seen = set()
    rows = []
    for c in sequence(raw["components"], "benchmark weights", 2, 24):
        fields(c, {"instrument", "weight_bp", "measure"}, "benchmark component")
        name = symbol(c["instrument"])
        if name in seen:
            raise ValueError("duplicate benchmark instrument")
        seen.add(name)
        w = integer(c["weight_bp"], "benchmark weight bp", 1, 10000)
        weight_sum += w
        measure = c["measure"]
        if name == cash["instrument"]:
            if measure != "stipulated_base_cash_return":
                raise ValueError("cash benchmark has explicit return basis")
            value = cash["stipulated_base_cash_return"]
        elif name in funds:
            if measure not in (
                "nav_gross_base_return",
                "market_gross_base_return",
                "market_net_accrued_base_return",
            ):
                raise ValueError("explicit common-cutoff base fund measure required")
            fund_measures.add(measure)
            compatible = funds[name]["matched_common_cutoff_base_returns"]
            value = compatible[measure] if compatible is not None else None
        else:
            raise ValueError("unknown benchmark component")
        rows.append(
            {
                "instrument": name,
                "weight_bp": w,
                "measure": measure,
                "conditional_component_return": value,
                "weighted_return_contribution": value * w / 10000 if value is not None else None,
            }
        )
    if len(fund_measures) > 1:
        raise ValueError("benchmark cannot mix fund gross/NAV/net return bases")
    if weight_sum != 10000:
        raise ValueError("benchmark opening weights must total exactly 10000 bp")
    complete = all(row["weighted_return_contribution"] is not None for row in rows)
    return {
        "status": "conditional_complete_common_cutoff" if complete else "withheld_missing_common_support",
        "components": rows,
        "fixed_weight_period_return": math.fsum(row["weighted_return_contribution"] for row in rows)
        if complete
        else None,
        "scope": "one explicit buy-and-hold reference period; no actual benchmark index, trading, rebalancing, fees or fund holdings inferred",
    }


def cross_market_report(payload):
    fields(
        payload,
        {
            "schema",
            "data_scope",
            "base_currency",
            "comparison_start_at",
            "comparison_end_at",
            "report_at",
            "max_mark_age_seconds",
            "funds",
            "cash",
            "benchmark",
            "adr_comparisons",
        },
        "cross-market",
    )
    if (
        payload["schema"] != "quantai-cross-market-fund-scenario-v1"
        or payload["data_scope"] != "stipulated_model_scenario"
    ):
        raise ValueError("stipulated cross-market scenario v1 required")
    base = code(payload["base_currency"])
    start, end, report = (
        clock(payload[k]) for k in ("comparison_start_at", "comparison_end_at", "report_at")
    )
    if not start < end <= report or (end - start).days > 3653:
        raise ValueError("positive bounded comparison period and report cutoff required")
    max_age = integer(payload["max_mark_age_seconds"], "age cutoff", 1, 86400)
    funds = {}
    for f in sequence(payload["funds"], "fund scenarios", 1, 16):
        result = fund_report(f, start, end, report, max_age, base)
        name = result["instrument"]
        if name in funds:
            raise ValueError("duplicate fund")
        funds[name] = result
    cash = benchmark_cash(payload["cash"], start, end)
    if cash["instrument"] in funds:
        raise ValueError("distinct cash instrument required")
    adr = [
        adr_report(r, end, report, max_age)
        for r in sequence(payload["adr_comparisons"], "ADR scenarios", 0, 16)
    ]
    return {
        "schema": "quantai-cross-market-fund-report-v1",
        "base_currency": base,
        "scope": "stipulated narrow fund scenario only; no actual investor, benchmark, tax, execution or licensed data",
        "funds": list(funds.values()),
        "cash": cash,
        "benchmark": benchmark_report(payload["benchmark"], funds, cash),
        "adr_comparisons": adr,
    }
