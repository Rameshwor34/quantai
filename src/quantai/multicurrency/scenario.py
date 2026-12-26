"""Deterministic currency-level local-price and FX scenario sensitivities."""
from __future__ import annotations

from fractions import Fraction

from .model import Fixture, Scenario, rational
from .valuation import value_basket


def scenario_result(fixture: Fixture, scenario: Scenario):
    """Shock closing valuation; no actual quote changes or route reselection.

    Local currency multiplier affects positions but never cash. FX multiplier
    affects both local cash and local marked positions as a stipulated direct
    base conversion sensitivity, not a coherent market quote or forecast.
    """
    if scenario not in fixture.scenarios:
        raise ValueError("scenario must be registered in fixture")
    closing = value_basket(fixture,fixture.closing_at)
    local = {v.currency:v.factor for v in scenario.local_price}
    fx = {v.currency:v.factor for v in scenario.fx}
    parts = []
    totals = []
    for row in closing.values:
        lp = local.get(row.code,Fraction(1))
        rate = fx.get(row.code,Fraction(1))
        if not row.active:
            stressed = Fraction(0)
        elif row.position_minor is None or row.factor is None:
            stressed = None
        else:
            stressed = (row.cash_minor+row.position_minor*lp)*row.factor*rate
        baseline = row.nav_minor
        delta = None if stressed is None or baseline is None else stressed-baseline
        totals.append(stressed)
        parts.append({"currency":row.code,"local_price_multiplier":rational(lp),
                      "fx_multiplier":rational(rate),"stressed_nav_base_minor":rational(stressed),
                      "change_base_minor":rational(delta)})
    total = None if any(v is None for v in totals) else sum(totals,Fraction(0))
    delta = None if total is None or closing.nav_minor is None else total-closing.nav_minor
    return {"name":scenario.name,"complete":total is not None,"stressed_nav_base_minor":rational(total),
            "change_base_minor":rational(delta),"currencies":parts}
