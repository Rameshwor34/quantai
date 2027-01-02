"""Retrospective issuer financing exposure; not a forecast, mark or equity return."""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime
from fractions import Fraction

UNIT = "USD_million"
BASIS = "consolidated_hedge_effective_principal"
ALL_VARIABLE = "all_reported_effective_variable"
FACILITY_ONLY = "revolving_credit_facility_only"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def amount(value: str) -> Fraction:
    require(type(value) is str and bool(re.fullmatch(r"(?:0|[1-9][0-9]{0,8})\.[0-9]", value)),
            "explicit nonnegative one-decimal USD million source value")
    return Fraction(value)


@dataclass(frozen=True)
class DebtSnapshot:
    issuer: str
    period_end: date
    filing_date: date
    acceptance_label: datetime
    unit: str
    basis: str
    fixed_principal: str
    variable_principal: str
    fixed_fair_value: str
    variable_fair_value: str
    sensitivity_scope: str
    sensitivity_principal: str
    reported_100bp_cost: str

    def __post_init__(self):
        require(type(self.issuer) is str and bool(re.fullmatch(r"[A-Z0-9_-]{1,32}", self.issuer)),
                "explicit issuer identity")
        require(type(self.period_end) is date and type(self.filing_date) is date
                and type(self.acceptance_label) is datetime and self.acceptance_label.tzinfo is None
                and self.period_end < self.acceptance_label.date() <= self.filing_date,
                "period, displayed EDGAR acceptance label and filing-date chronology")
        require(self.unit == UNIT and self.basis == BASIS, "incompatible reporting unit or exposure basis")
        fixed, variable, fixed_fair, variable_fair, exposed, reported = map(amount, (
            self.fixed_principal, self.variable_principal, self.fixed_fair_value,
            self.variable_fair_value, self.sensitivity_principal, self.reported_100bp_cost))
        require(fixed + variable > 0, "positive consolidated principal")
        require((fixed > 0 or fixed_fair == 0) and (variable > 0 or variable_fair == 0),
                "fair value without corresponding principal")
        require(self.sensitivity_scope in (ALL_VARIABLE, FACILITY_ONLY), "explicit narrative scope")
        require(exposed <= variable, "sensitivity scope cannot exceed effective variable principal")
        if self.sensitivity_scope == ALL_VARIABLE:
            require(exposed == variable, "all-variable sensitivity scope must equal table variable principal")
        # Independently displayed source statements may differ. Preserve instead of rejecting or overwriting.
        require(reported >= 0, "nonnegative displayed magnitude")


def review(snapshot: DebtSnapshot, *, shock_bp: int) -> dict:
    require(type(shock_bp) is int and -1000 <= shock_bp <= 1000, "explicit bounded signed integer bp")
    fixed, variable, fixed_fair, variable_fair, exposed, reported = map(amount, (
        snapshot.fixed_principal, snapshot.variable_principal, snapshot.fixed_fair_value,
        snapshot.variable_fair_value, snapshot.sensitivity_principal, snapshot.reported_100bp_cost))
    # Source displays USD millions to one decimal: positive midpoint rounded upward.
    unrounded_100 = exposed / 100
    scaled = unrounded_100 * 10 + Fraction(1, 2)
    expected_display = Fraction(scaled.numerator // scaled.denominator, 10)
    shock = Fraction(shock_bp, 10000)
    total = fixed + variable
    return {
        "issuer": snapshot.issuer, "period_end": snapshot.period_end.isoformat(),
        "filing_date": snapshot.filing_date.isoformat(),
        "edgar_acceptance_display_label": snapshot.acceptance_label.isoformat(sep=" "),
        "unit": UNIT, "basis": BASIS, "shock_bp": shock_bp,
        "principal_total": str(total), "effective_variable_share": str(variable/total),
        "fixed_fair_minus_principal": str(fixed_fair-fixed),
        "variable_fair_minus_principal": str(variable_fair-variable),
        "total_fair_minus_principal": str(fixed_fair+variable_fair-total),
        "narrative_scope": snapshot.sensitivity_scope,
        "narrative_scope_principal": str(exposed),
        "narrative_excluded_variable_principal": str(variable-exposed),
        "narrative_100bp_unrounded": str(unrounded_100),
        "narrative_100bp_expected_rounded": str(expected_display),
        "narrative_100bp_reported": str(reported),
        "narrative_100bp_rounded_difference": str(reported-expected_display),
        "narrative_100bp_matches": reported == expected_display,
        "conditional_narrative_scope_cost_change": str(exposed*shock),
        "conditional_all_effective_variable_cost_change": str(variable*shock),
        "incorrect_all_principal_cost_change": str(total*shock),
        "incorrect_minus_all_variable_cost_change": str(fixed*shock),
        "actual_annual_interest_cost_change": None, "actual_refinancing": None,
        "actual_swap_value_change": None, "actual_equity_return": None,
        "actual_historical_receipt": None,
    }


def compare(left: DebtSnapshot, right: DebtSnapshot) -> dict:
    require(left.issuer == right.issuer and left.period_end < right.period_end,
            "same issuer and strictly later observation")
    require(left.unit == right.unit and left.basis == right.basis, "incompatible unit or basis")
    variable_delta = amount(right.variable_principal) - amount(left.variable_principal)
    comparable = left.sensitivity_scope == right.sensitivity_scope
    return {
        "earlier_period": left.period_end.isoformat(), "later_period": right.period_end.isoformat(),
        "effective_variable_principal_change": str(variable_delta),
        "conditional_all_variable_100bp_sensitivity_change": str(variable_delta/100),
        "issuer_narrative_scope_comparable": comparable,
        "reported_100bp_cost_change": str(amount(right.reported_100bp_cost)-amount(left.reported_100bp_cost))
        if comparable else None,
        "causal_rate_effect": None, "actual_earnings_change": None,
    }


def filing_label_status(snapshot: DebtSnapshot, evaluation_day: date) -> dict:
    require(type(evaluation_day) is date, "explicit calendar date")
    if evaluation_day < snapshot.filing_date:
        status = "before_filing_date_label"
    elif evaluation_day == snapshot.filing_date:
        status = "same_filing_date_intraday_availability_unknown"
    else:
        status = "after_filing_date_label_not_actual_receipt"
    return {"status": status, "actual_historical_availability_verified": False,
            "actual_historical_receipt": None}
