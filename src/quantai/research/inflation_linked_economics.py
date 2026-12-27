"""Stipulated inflation-linked bond cashflows and real purchasing-power bridge.

Illustrative lagged monthly index convention with as-known vintage admission.
Not an actual TIPS, linker pricing library, market data or tax/account claim.
"""

from __future__ import annotations

import calendar
import math
from datetime import date

from quantai.multicurrency.model import clock, code, symbol
from quantai.research.derivative_economics import day, fields, integer, number, sequence
from quantai.research.fixed_income import FixedCouponBond


class MissingIndex(ValueError):
    """A required reference CPI month lacks an observed as-known value."""


def month(value):
    if type(value) is not str or len(value) != 7:
        raise ValueError("canonical YYYY-MM reference label required")
    d = day(value + "-01")
    return d


def move_month(d, n):
    y, m = divmod(d.year * 12 + d.month - 1 + n, 12)
    return date(y, m + 1, 1)


def month_key(d):
    return d.isoformat()[:7]


def vintage_table(rows, report_cut):
    table = {}
    seen = set()
    for row in sequence(rows, "reference CPI vintages", 2, 400):
        fields(row, {"month", "value", "published_at", "observed_at"}, "CPI vintage")
        m = month(row["month"])
        pub, obs = clock(row["published_at"]), clock(row["observed_at"])
        if not pub <= obs <= report_cut or pub.date() < move_month(m, 1):
            raise ValueError("CPI completed-month source/publication/observation chronology invalid")
        key = m, pub
        if key in seen:
            raise ValueError("duplicate CPI month/publication vintage")
        seen.add(key)
        value = number(row["value"], "CPI level", 0.000001, 10**8)
        table.setdefault(m, []).append((pub, obs, value))
    for values in table.values():
        values.sort(key=lambda row: row[0])
    return table


def index_level(table, m, cut):
    eligible = [(pub, obs, val) for pub, obs, val in table.get(m, []) if pub <= obs <= cut]
    if not eligible:
        raise MissingIndex(f"no CPI month {month_key(m)} observable by {cut.isoformat()}")
    pub, obs, value = eligible[-1]
    return {
        "month": month_key(m),
        "value": value,
        "published_at": pub.isoformat(),
        "observed_at": obs.isoformat(),
    }


def lagged_reference(table, cut, lag):
    """Simplified daily lagged reference: linearly interpolate lagged months."""
    d = cut.date()
    m = move_month(date(d.year, d.month, 1), -lag)
    a = index_level(table, m, cut)
    f = (d.day - 1) / calendar.monthrange(d.year, d.month)[1]
    # A zero interpolation weight does not require an unavailable next month.
    b = index_level(table, move_month(m, 1), cut) if f else None
    idx = (1 - f) * a["value"] + f * b["value"] if b is not None else a["value"]
    return {
        "valuation_at": cut.isoformat(),
        "left_vintage": a,
        "right_vintage": b,
        "right_weight": f,
        "reference_level": idx,
    }


def declared_quote(raw, cut, report, label):
    fields(raw, {"real_clean_price_per_100_indexed_face", "source_at", "observed_at"}, label)
    source, obs = clock(raw["source_at"]), clock(raw["observed_at"])
    if source != cut or not source <= obs <= report:
        raise ValueError(f"{label}: quote must identify exact valuation cutoff and report-known source")
    return number(raw["real_clean_price_per_100_indexed_face"], label, 0.000001, 10**6), obs <= cut


def deflation_factor(raw, start, end, report):
    if raw is None:
        return None
    fields(raw, {"index_label", "opening_price_level", "ending_price_level"}, "purchasing power")
    label = symbol(raw["index_label"])

    def item(x, cut):
        fields(x, {"economic_date", "price_level", "published_at", "observed_at"}, "price-level observation")
        pub, obs = clock(x["published_at"]), clock(x["observed_at"])
        if day(x["economic_date"]) != cut.date() or pub.date() < cut.date() or not pub <= obs <= report:
            raise ValueError("price-level endpoint/date or observation chronology inconsistent")
        return number(x["price_level"], "price level", 0.000001, 10**8), obs <= cut

    a, a_known = item(raw["opening_price_level"], start)
    b, b_known = item(raw["ending_price_level"], end)
    return {
        "index_label": label,
        "opening_price_level": a,
        "ending_price_level": b,
        "economic_price_level_factor": b / a,
        "opening_known_at_cutoff": a_known,
        "ending_known_at_cutoff": b_known,
        "scope": "separately supplied economic price-level endpoints, not lagged linker index or forecast",
    }


def inflation_compensation(raw, end, report, currency):
    if raw is None:
        return None
    fields(
        raw,
        {
            "currency",
            "maturity",
            "nominal_zero_continuous_bp",
            "real_zero_continuous_bp",
            "nominal_source_at",
            "nominal_observed_at",
            "real_source_at",
            "real_observed_at",
        },
        "inflation compensation",
    )
    if code(raw["currency"]) != currency or day(raw["maturity"]) <= end.date():
        raise ValueError("same currency and future same maturity required")
    known = []
    for name in ("nominal", "real"):
        source, obs = clock(raw[f"{name}_source_at"]), clock(raw[f"{name}_observed_at"])
        if source != end or not source <= obs <= report:
            raise ValueError("exact shared curve reference cutoff and report-known observation required")
        known.append(obs <= end)
    nominal = number(raw["nominal_zero_continuous_bp"], "nominal zero rate", -5000, 10000)
    real = number(raw["real_zero_continuous_bp"], "real zero rate", -5000, 10000)
    spread = nominal - real
    t = (day(raw["maturity"]) - end.date()).days / 365
    return {
        "same_maturity": raw["maturity"],
        "nominal_zero_continuous_bp": nominal,
        "real_zero_continuous_bp": real,
        "conditional_inflation_compensation_bp": spread,
        "horizon_years_act365f": t,
        "mechanical_compounded_compensation_over_horizon": math.expm1(spread * t / 10000),
        "both_quotes_known_at_cutoff": all(known),
        "scope": "stipulated matched zero-rate difference, not expected inflation; liquidity, risk and indexation premia unseparated",
    }


def linker_report(payload):
    fields(
        payload,
        {
            "schema",
            "data_scope",
            "bond",
            "reference_index_label",
            "index_lag_months",
            "issue_at",
            "opening_at",
            "ending_at",
            "report_at",
            "cpi_vintages",
            "payment_cutoffs",
            "opening_quote",
            "ending_quote",
            "principal_floor_at_maturity",
            "nominal_reinvestment_annual_effective_bp",
            "purchasing_power",
            "inflation_compensation",
        },
        "inflation-linked bond",
    )
    if (
        payload["schema"] != "quantai-inflation-linked-scenario-v1"
        or payload["data_scope"] != "stipulated_model_scenario"
    ):
        raise ValueError("stipulated linker scenario v1 required")
    bond = FixedCouponBond.parse(payload["bond"])
    label = symbol(payload["reference_index_label"])
    lag = integer(payload["index_lag_months"], "index lag calendar months", 1, 12)
    issue, opening, ending, report = (
        clock(payload[k]) for k in ("issue_at", "opening_at", "ending_at", "report_at")
    )
    if issue.date() != bond.boundaries[0] or not issue <= opening < ending <= report:
        raise ValueError("issue/open/close/report ordering or bond start mismatch")
    if not bond.boundaries[0] <= opening.date() < ending.date() <= bond.maturity:
        raise ValueError("holding dates must be inside regular coupon schedule")
    floor = payload["principal_floor_at_maturity"]
    if type(floor) is not bool:
        raise ValueError("explicit maturity principal floor choice required")
    rate = (
        number(
            payload["nominal_reinvestment_annual_effective_bp"],
            "effective nominal reinvestment bp",
            -9000,
            10000,
        )
        / 10000
    )
    open_quote, open_known = declared_quote(
        payload["opening_quote"], opening, report, "opening real clean quote"
    )
    if ending.date() == bond.maturity:
        if payload["ending_quote"] is not None:
            raise ValueError("maturity ending value after payment has no clean quote")
        end_quote, end_known = None, None
    else:
        end_quote, end_known = declared_quote(
            payload["ending_quote"], ending, report, "ending real clean quote"
        )
    payable = {d: (c, p) for d, c, p in bond.flows() if opening.date() < d <= ending.date()}
    pay_clocks = {}
    for p in sequence(payload["payment_cutoffs"], "in-period payment cutoffs", 0, 120):
        fields(p, {"date", "cutoff_at"}, "coupon payment cutoff")
        d, at = day(p["date"]), clock(p["cutoff_at"])
        if d not in payable or d in pay_clocks or at.date() != d or not opening < at <= ending:
            raise ValueError("explicit payment cutoff for each in-period scheduled date required")
        pay_clocks[d] = at
    if set(pay_clocks) != set(payable):
        raise ValueError("complete modeled payment schedule required")
    table = vintage_table(payload["cpi_vintages"], report)
    pp = deflation_factor(payload["purchasing_power"], opening, ending, report)
    compensation = inflation_compensation(payload["inflation_compensation"], ending, report, bond.currency)
    base = {
        "schema": "quantai-inflation-linked-report-v1",
        "currency": bond.currency,
        "scope": "stipulated lagged-index regular-coupon model; no actual CPI, TIPS terms, floor value or market bond price",
        "reference_index_label": label,
        "index_lag_months": lag,
        "principal_floor_at_maturity": floor,
        "purchasing_power_input": pp,
        "inflation_compensation": compensation,
    }
    try:
        # Freeze issue-time base reference even if later revisions exist;
        # compute each subsequent fixing from vintages observable by that
        # specific date. This is a stated model policy, not inferred bond law.
        issue_idx = lagged_reference(table, issue, lag)
        denominator = issue_idx["reference_level"]

        def ref(cut):
            result = lagged_reference(table, cut, lag)
            return {**result, "issue_frozen_index_ratio": result["reference_level"] / denominator}

        open_ref = ref(opening)
        end_ref = ref(ending)
        oi, ei = open_ref["issue_frozen_index_ratio"], end_ref["issue_frozen_index_ratio"]
        op_clean = bond.face * open_quote / 100 * oi
        op_accrued = bond.accrued(opening.date()) * oi
        opening_dirty = op_clean + op_accrued
        end_clean = bond.face * end_quote / 100 * ei if end_quote is not None else 0.0
        end_accrued = bond.accrued(ending.date()) * ei if end_quote is not None else 0.0
        ending_dirty = end_clean + end_accrued
        if not math.isfinite(opening_dirty) or opening_dirty <= 0 or not math.isfinite(ending_dirty):
            raise ArithmeticError("positive finite opening model dirty price required")
        cashflows = []
        for d, (coupon, principal) in sorted(payable.items()):
            obs = ref(pay_clocks[d])
            ratio = obs["issue_frozen_index_ratio"]
            coupon_cash = coupon * ratio
            indexed_principal = principal * ratio
            floor_adjustment = max(0.0, principal - indexed_principal) if principal and floor else 0.0
            principal_cash = indexed_principal + floor_adjustment
            cash = coupon_cash + principal_cash
            horizon = (ending.date() - d).days / 365
            reinvested = cash * (1 + rate) ** horizon
            cashflows.append(
                {
                    "date": d.isoformat(),
                    "index_reference": obs,
                    "real_coupon_face_basis": coupon,
                    "nominal_indexed_coupon": coupon_cash,
                    "uncapped_indexed_principal": indexed_principal,
                    "maturity_floor_adjustment": floor_adjustment,
                    "nominal_principal_cash": principal_cash,
                    "stipulated_payment_cash": cash,
                    "reinvestment_interest": reinvested - cash,
                    "terminal_nominal_cash_value": reinvested,
                }
            )
    except MissingIndex as exc:
        return {
            **base,
            "status": "withheld_missing_as_known_cpi",
            "reason": str(exc),
            "nominal_holding_return": None,
            "real_purchasing_power_holding_return": None,
        }
    terminal_cash = math.fsum(r["terminal_nominal_cash_value"] for r in cashflows)
    coupons = math.fsum(r["nominal_indexed_coupon"] for r in cashflows)
    principal = math.fsum(r["nominal_principal_cash"] for r in cashflows)
    interest = math.fsum(r["reinvestment_interest"] for r in cashflows)
    final = ending_dirty + terminal_cash
    pnl = final - opening_dirty
    residual = pnl - (ending_dirty - opening_dirty + coupons + principal + interest)
    if abs(residual) > 1e-9 * max(1, abs(final), abs(opening_dirty), abs(pnl)):
        raise ArithmeticError("linker cashflow holding P&L does not reconcile")
    nominal_return = final / opening_dirty - 1
    real_return = (1 + nominal_return) / pp["economic_price_level_factor"] - 1 if pp is not None else None
    return {
        **base,
        "status": "conditional_model_holding",
        "issue_frozen_reference": issue_idx,
        "opening_reference": open_ref,
        "ending_reference": end_ref,
        "opening_nominal_clean": op_clean,
        "opening_nominal_accrued": op_accrued,
        "opening_nominal_dirty": opening_dirty,
        "ending_nominal_clean_after_payments": end_clean,
        "ending_nominal_accrued": end_accrued,
        "ending_nominal_dirty": ending_dirty,
        "opening_quote_known_at_cutoff": open_known,
        "ending_quote_known_at_cutoff": end_known,
        "payment_cashflows": cashflows,
        "nominal_coupon_total": coupons,
        "nominal_principal_total": principal,
        "nominal_reinvestment_interest": interest,
        "terminal_nominal_cash": terminal_cash,
        "terminal_nominal_wealth": final,
        "nominal_pnl": pnl,
        "holding_pnl_reconciliation_residual": residual,
        "nominal_holding_return": nominal_return,
        "real_purchasing_power_holding_return": real_return,
        "quote_scope": "supplied real clean quote x indexed face plus modeled accrued coupon, floor embedded quote not separately valued",
        "cashflow_scope": "stipulated nominal payments only, regular schedule with no business-day adjustment",
        "real_return_scope": "nominal wealth factor divided by separate ex-post economic price-level factor",
    }
