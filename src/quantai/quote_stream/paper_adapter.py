"""Exact quote-only bridge into the existing synthetic USD paper contract.

Each source/feed/instrument is projected independently. No broker, quote
authentication, fills, routing, exchange connectivity or order submission.
"""
from __future__ import annotations

from quantai.paper.model import MAX_LOTS, MAX_PRICE_CENTS, Instrument, Policy, Quote
from quantai.paper.simulator import PaperEngine

from .model import NS, Normalized, Stream

PAPER_CODES=(
    "converted","non_usd","subsecond_clock","fractional_price_cents","off_tick",
    "fractional_lots","paper_bounds",
)


def project_quote(stream:Stream,quote:Normalized)->tuple[str,Quote|None]:
    if type(stream) is not Stream or type(quote) is not Normalized or quote.stream_id!=stream.stream_id:
        raise ValueError("wrong projection stream")
    if (quote.event_ns>quote.arrival_ns or quote.arrival_ns-quote.event_ns>stream.max_age_ns
            or min(quote.bid,quote.ask,quote.bid_native_units,quote.ask_native_units)<=0
            or quote.bid>quote.ask):
        raise ValueError("only admitted quote candidates may be projected")
    if stream.price_currency!="USD":
        return "non_usd",None
    # Even a single truncated quote can change ordering relative to a paper
    # command at that whole second. Reject all lossy clock conversions.
    if quote.event_ns%NS or quote.arrival_ns%NS:
        return "subsecond_clock",None
    unit=stream.native_units_per_paper_lot
    prices=(quote.bid*unit*100,quote.ask*unit*100)
    if any(p.denominator!=1 for p in prices):
        return "fractional_price_cents",None
    if any(p.numerator%stream.paper_tick_cents_per_lot for p in prices):
        return "off_tick",None
    lots=(quote.bid_native_units/unit,quote.ask_native_units/unit)
    if any(v.denominator!=1 for v in lots):
        return "fractional_lots",None
    if any(not 1<=p.numerator<=MAX_PRICE_CENTS for p in prices) or any(not 1<=v.numerator<=MAX_LOTS for v in lots):
        return "paper_bounds",None
    # Exact displayed-lot conversion precedes a deliberately hypothetical
    # per-side cap. The cap cannot increase displayed size or prove liquidity.
    bid_cap,ask_cap=(min(v.numerator,stream.synthetic_capacity_limit_lots) for v in lots)
    event_at=quote.event_at[:19]+"Z"
    arrival_at=quote.arrival_at[:19]+"Z"
    return "converted",Quote(stream.paper_symbol,event_at,arrival_at,prices[0].numerator,
                             prices[1].numerator,bid_cap,ask_cap)


def paper_engine(stream:Stream)->PaperEngine:
    """Independent quote-only harness; no orders are produced or admitted here."""
    if stream.price_currency!="USD":
        raise ValueError("non-USD paper harness unsupported")
    instrument=Instrument(stream.paper_symbol,stream.native_units_per_paper_lot,
                          stream.paper_tick_cents_per_lot,"USD")
    max_age=(stream.max_age_ns+NS-1)//NS
    policy=Policy(100000,0,100000,100000,1,1,1,max_age)
    return PaperEngine((instrument,),policy)
