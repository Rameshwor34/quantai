"""Explicit exact economic unit conversions; no implicit cross-kind transforms.

Native values and conversion scale remain in each receipt. A declaration is
not source authenticity, availability, price-basis or trading evidence.
"""
from __future__ import annotations

import re
from fractions import Fraction as F

VERSION = "quantai-economic-unit-registry-v1"
NUMBER = re.compile(r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]{1,18}|/[1-9][0-9]{0,17})?\Z")
IDENT = re.compile(r"[A-Za-z0-9_.-]{1,48}\Z")
CCY = re.compile(r"[A-Z]{3}\Z")
PERIOD = ("period_seconds",)
RATE_BASIS = ("simple_annual_quote", "effective_annual_quote", "continuous_annual_quote", "published_annual_quote")
MAX_VALUE = F(10**15)
MIN_NONZERO = F(1, 10**18)
# Units with identical numeric scales are deliberately distinguished by kind.
RATE = {"annual_fraction": F(1), "annual_percent": F(1,100), "annual_bp": F(1,10000)}
CHANGE = {"change_fraction": F(1), "change_percent": F(1,100), "change_bp": F(1,10000)}
SIMPLE = {"return_fraction": F(1), "return_percent": F(1,100), "return_bp": F(1,10000)}
LOG = {"log_fraction": F(1), "log_percent": F(1,100), "log_bp": F(1,10000)}
FUNDING = {"funding_fraction": F(1), "funding_percent": F(1,100), "funding_bp": F(1,10000)}
PROBABILITY = {"probability_fraction": F(1), "probability_percent": F(1,100)}
KINDS = {
    "cpi_index_change": ("change_fraction", CHANGE, ("reference_id","period_months")),
    "simple_total_return": ("return_fraction", SIMPLE, ("currency","period_seconds","cost_basis")),
    "log_reference_change": ("log_fraction", LOG, ("reference_id","period_seconds")),
    "annual_rate_level": ("annual_fraction", RATE, ("reference_id","quote_basis")),
    "annual_rate_change": ("annual_fraction", RATE, ("reference_id","quote_basis","period_seconds")),
    "period_funding_rate": ("funding_fraction", FUNDING, ("reference_id","period_seconds")),
    "probability": ("probability_fraction", PROBABILITY, ("event_id","period_seconds")),
    "money_amount": ("currency_major", {"currency_major":F(1),"currency_minor":None}, ("currency","minor_digits")),
    "equity_raw_close": ("major_per_share", {"major_per_share":F(1),"close_ticks":None},
                         ("currency","reference_id","tick_scale","price_basis")),
    # Distinct signed crude-oil price domains. An observed settlement is not
    # an equity close, spot reference, cash balance or investment return.
    "futures_settlement_quote": ("major_per_barrel", {"major_per_barrel":F(1),"settlement_ticks":None},
                                 ("currency","reference_id","tick_scale","price_basis")),
    "commodity_spot_quote": ("major_per_barrel", {"major_per_barrel":F(1),"spot_quote_cents":None},
                             ("currency","reference_id","tick_scale","price_basis")),
    "futures_calendar_spread_quote": ("major_per_barrel", {"major_per_barrel":F(1),"spread_ticks":None},
                                      ("currency","near_id","deferred_id","tick_scale","price_basis")),
    "index_level": ("index_points", {"index_points":F(1),"index_ticks":None},
                    ("reference_id","base_id","tick_scale")),
    "share_volume": ("shares", {"shares":F(1)}, ("reference_id","period_seconds","volume_basis")),
    "fx_quote": ("quote_major_per_base_major", {"quote_major_per_base_major":F(1)},
                 ("base_currency","quote_currency")),
}


INTEGRAL_UNITS = ("currency_minor","close_ticks","index_ticks","shares","settlement_ticks","spot_quote_cents","spread_ticks")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def _value(value):
    require(type(value) in (int,str), "native exact integer or decimal/rational text required")
    s=str(value)
    require(0<len(s)<=48 and NUMBER.fullmatch(s), "invalid exact numeric syntax or precision")
    f=F(s)
    require(abs(f)<=MAX_VALUE, "native numeric magnitude exceeds declared bound")
    return f,s


def _identifier(value):
    require(type(value) is str and IDENT.fullmatch(value), "bounded semantic identifier required")


def _currency(value):
    require(type(value) is str and CCY.fullmatch(value), "explicit three-letter currency required")


def _context(kind, ctx):
    require(kind in KINDS and type(ctx) is dict and set(ctx)==set(KINDS[kind][2]), "exact semantic context required")
    for key in ("currency","base_currency","quote_currency"):
        if key in ctx:
            _currency(ctx[key])
    for key in ("reference_id","base_id","event_id","near_id","deferred_id"):
        if key in ctx:
            _identifier(ctx[key])
    if "period_seconds" in ctx:
        require(type(ctx["period_seconds"]) is int and 0<ctx["period_seconds"]<=366*86400*100, "invalid explicit period")
    if "period_months" in ctx:
        require(type(ctx["period_months"]) is int and 1<=ctx["period_months"]<=12, "invalid explicit calendar-month horizon")
    if "quote_basis" in ctx:
        require(ctx["quote_basis"] in RATE_BASIS, "annual quote basis required; no inferred compounding")
    if "cost_basis" in ctx:
        require(ctx["cost_basis"] in ("gross","net"), "explicit return cost basis required")
    if "minor_digits" in ctx:
        require(type(ctx["minor_digits"]) is int and 0<=ctx["minor_digits"]<=6, "declared minor-unit scale required")
    if "tick_scale" in ctx:
        require(type(ctx["tick_scale"]) is int and ctx["tick_scale"] in (1,10,100,1000,10000,100000,1000000),
                "declared tick scale required")
    if "price_basis" in ctx:
        require(ctx["price_basis"]=={"equity_raw_close":"raw_close",
                                     "futures_settlement_quote":"named_contract_settlement",
                                     "commodity_spot_quote":"spot_reference",
                                     "futures_calendar_spread_quote":"near_minus_deferred"}[kind],
                "price basis incompatible with semantic kind")
    if "volume_basis" in ctx:
        require(ctx["volume_basis"]=="native_shares", "share volume basis required")
    if kind=="futures_calendar_spread_quote":
        require(ctx["near_id"]!=ctx["deferred_id"], "calendar spread requires distinct named contracts")
    if kind=="commodity_spot_quote":
        require(ctx["tick_scale"]==100, "spot quote cents require declared cent display scale")
    if kind=="fx_quote":
        require(ctx["base_currency"]!=ctx["quote_currency"], "FX identity pair not a conversion")
    return dict(sorted(ctx.items()))


def _scale(kind,unit,ctx):
    require(type(unit) is str and unit in KINDS[kind][1], "unit not permitted for this semantic kind")
    x=KINDS[kind][1][unit]
    if x is not None:
        return x
    if unit=="currency_minor":
        return F(1,10**ctx["minor_digits"])
    return F(1,ctx["tick_scale"])


def _domain(kind,v):
    require(abs(v)<=MAX_VALUE and (not v or abs(v)>=MIN_NONZERO), "canonical overflow or underflow bound")
    if kind in ("equity_raw_close","index_level","fx_quote"):
        require(v>0, "positive price/index/FX domain required")
    elif kind=="share_volume":
        require(v>=0 and v.denominator==1, "nonnegative integral share volume required")
    elif kind=="simple_total_return":
        require(v>=-1, "simple total return below complete loss")
    elif kind=="cpi_index_change":
        require(v>-1, "CPI ratio must remain positive")
    elif kind=="probability":
        require(0<=v<=1, "probability domain")


def convert(*,kind,native_value,native_unit,target_unit,context):
    """Exact scale conversion within a single economic kind/context only."""
    require(type(kind) is str and kind in KINDS, "unknown semantic kind")
    ctx=_context(kind,context)
    f,text=_value(native_value)
    mult=_scale(kind,native_unit,ctx)
    if native_unit in INTEGRAL_UNITS:
        require(f.denominator==1, "native count/tick/minor amount must be integral")
    canonical=f*mult
    _domain(kind,canonical)
    target_mult=_scale(kind,target_unit,ctx)
    target=canonical/target_mult
    require(abs(target)<=MAX_VALUE and (not target or abs(target)>=MIN_NONZERO), "transformed magnitude outside bound")
    if target_unit in INTEGRAL_UNITS:
        require(target.denominator==1, "conversion cannot exactly represent integral target; no rounding")
    return {"schema":VERSION,"kind":kind,"context":ctx,"native_value":text,"native_unit":native_unit,
            "native_to_canonical_scale":str(mult),"canonical_value":str(canonical),"canonical_unit":KINDS[kind][0],
            "transformed_value":str(target),"transformed_unit":target_unit,
            "transformed_to_canonical_scale":str(target_mult),"exact_scale_conversion":True,
            "market_or_source_validity_certified":False}


def compatible(a,b):
    """Only exact same kind/context permits direct comparison, not just matching scales."""
    require(a["schema"]==b["schema"]==VERSION and a["kind"]==b["kind"] and a["context"]==b["context"],
            "incompatible economic kind, basis, currency, reference or horizon")
    # Recompute and reject forged or mutated receipts before value comparison.
    for r in (a,b):
        require(r==convert(kind=r["kind"],native_value=r["native_value"],native_unit=r["native_unit"],
                           target_unit=r["transformed_unit"],context=r["context"]), "unit receipt does not recompute")
    return F(a["canonical_value"]),F(b["canonical_value"])
