"""Exact as-observed fixed-basket NAV and decomposition."""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction

from .fx import Conversion, conversion, minor_factor
from .model import Fixture, Mark, age, rational


def _latest_mark(fixture: Fixture, instrument: str, at: str) -> Mark | None:
    observed = (v for v in fixture.marks if v.symbol == instrument and v.observed_at <= at)
    value = max(observed, key=lambda v:v.observed_at, default=None)
    if value is None or not 0 <= age(at, value.event_at) <= fixture.max_mark_age_seconds:
        return None
    return value


@dataclass(frozen=True, slots=True)
class CurrencyValue:
    code: str
    minor_digits: int
    cash_minor: int
    position_count: int
    missing_mark_count: int
    position_minor: int | None
    oldest_mark_age_seconds: int | None
    conversion: Conversion
    factor: Fraction | None

    @property
    def active(self):
        return self.cash_minor > 0 or self.position_count > 0

    @property
    def total_minor(self):
        return None if self.position_minor is None else self.cash_minor+self.position_minor

    @property
    def nav_minor(self):
        if not self.active:
            return Fraction(0)
        if self.total_minor is None or self.factor is None:
            return None
        return self.total_minor*self.factor

    def document(self):
        return {"currency":self.code, "minor_digits":self.minor_digits, "active":self.active,
                "cash_minor":rational(self.cash_minor), "position_count":self.position_count,
                "missing_mark_count":self.missing_mark_count, "position_minor":rational(self.position_minor),
                "local_total_minor":rational(self.total_minor),
                "oldest_mark_age_seconds":self.oldest_mark_age_seconds,
                "fx":self.conversion.document(), "base_minor_per_local_minor":rational(self.factor),
                "nav_base_minor":rational(self.nav_minor)}


@dataclass(frozen=True, slots=True)
class Snapshot:
    at: str
    base_currency: str
    values: tuple[CurrencyValue, ...]

    @property
    def nav_minor(self):
        vals = [v.nav_minor for v in self.values]
        return None if any(v is None for v in vals) else sum(vals, Fraction(0))

    def document(self):
        return {"at":self.at, "base_currency":self.base_currency,
                "nav_complete":self.nav_minor is not None, "nav_base_minor":rational(self.nav_minor),
                "missing_mark_count":sum(v.missing_mark_count for v in self.values),
                "missing_fx_currency_count":sum(v.active and v.factor is None for v in self.values),
                "currencies":[v.document() for v in self.values]}


def value_basket(fixture: Fixture, at: str) -> Snapshot:
    age(at, at)
    rows = []
    cash = {v.currency:v.minor for v in fixture.cash}
    for currency in sorted(fixture.currencies, key=lambda v:v.code):
        positions = tuple(p for p in fixture.positions if p.currency == currency.code)
        marks = [_latest_mark(fixture, p.symbol, at) for p in positions]
        missing = sum(v is None for v in marks)
        subtotal = None if missing else sum(p.units*m.minor_per_unit for p,m in zip(positions,marks,strict=True))
        oldest = max((age(at,v.event_at) for v in marks if v is not None),default=None)
        balance = cash.get(currency.code,0)
        result = (conversion(fixture,currency.code,at) if balance or positions
                  else Conversion("inactive-no-conversion-required",None,()))
        rows.append(CurrencyValue(currency.code,currency.minor_digits,balance,len(positions),
                                  missing,subtotal,oldest,result,minor_factor(fixture,currency.code,result)))
    return Snapshot(at,fixture.base_currency,tuple(rows))


COMPONENTS = ("local_price_base_minor", "cash_fx_base_minor", "opening_position_fx_base_minor",
              "pure_fx_base_minor", "price_fx_interaction_base_minor", "total_change_base_minor",
              "reconciliation_residual_base_minor")


def _missing_components():
    return dict.fromkeys(COMPONENTS)


def _components(a: CurrencyValue,b: CurrencyValue):
    if a.code != b.code or a.cash_minor != b.cash_minor or a.position_count != b.position_count:
        raise ArithmeticError("attribution scope is fixed basket only")
    if not a.active and not b.active:
        return dict.fromkeys(COMPONENTS,Fraction(0))
    if (a.position_minor is None or b.position_minor is None or a.factor is None or b.factor is None):
        return _missing_components()
    delta_p = b.position_minor-a.position_minor
    delta_r = b.factor-a.factor
    local_effect = delta_p*a.factor
    cash_effect = a.cash_minor*delta_r
    position_effect = a.position_minor*delta_r
    fx_effect = cash_effect+position_effect
    interaction = delta_p*delta_r
    total = b.nav_minor-a.nav_minor
    residual = total-local_effect-fx_effect-interaction
    if residual:
        raise ArithmeticError("exact fixed-basket decomposition failed")
    return dict(zip(COMPONENTS,(local_effect,cash_effect,position_effect,fx_effect,interaction,total,residual),strict=True))


def attribution(fixture: Fixture):
    """Exact cash and unrealized local-price/FX/cross effects of fixed holdings.

    Price effect at opening FX; FX effect applied to opening cash and position;
    cross term captures simultaneous local price and FX changes. No transaction
    P&L, flows, realized returns or assumption of identical market feed route.
    """
    opening = value_basket(fixture,fixture.opening_at)
    closing = value_basket(fixture,fixture.closing_at)
    components = []
    rows = []
    for a,b in zip(opening.values,closing.values,strict=True):
        effect = _components(a,b)
        components.append(effect)
        rows.append({"currency":a.code,"complete":all(v is not None for v in effect.values()),
                     "fx_route_label_changed":a.conversion.route != b.conversion.route,
                     **{k:rational(v) for k,v in effect.items()}})
    totals = {}
    for key in COMPONENTS:
        vals = [r[key] for r in components]
        totals[key] = None if any(v is None for v in vals) else sum(vals,Fraction(0))
    if opening.nav_minor is not None and closing.nav_minor is not None:
        if totals["total_change_base_minor"] != closing.nav_minor-opening.nav_minor:
            raise ArithmeticError("aggregate attribution failed")
    elif totals["total_change_base_minor"] is not None:
        raise ArithmeticError("incomplete attribution must be null")
    return {"complete":totals["total_change_base_minor"] is not None,
            "currencies":rows, **{k:rational(v) for k,v in totals.items()}}
