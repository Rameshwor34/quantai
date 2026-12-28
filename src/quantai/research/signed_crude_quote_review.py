"""Named-contract signed settlement mark arithmetic; no fills or actual clearing.

A retrospective regulatory quote is not an investable return or timestamped
receipt. Physical delivery, costs, actual variation settlement and holdings
are deliberately outside this review.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from fractions import Fraction

from quantai.data.economic_units import compatible, convert, require


@dataclass(frozen=True)
class Quote:
    label: date
    reference_id: str
    kind: str
    usd_per_barrel: str

    def __post_init__(self):
        require(type(self.label) is date, "explicit retrospective date label")
        require(self.kind in ("futures_settlement_quote", "commodity_spot_quote"),
                "crude reference quote kind required")
        self.receipt()

    def receipt(self):
        future = self.kind == "futures_settlement_quote"
        return convert(kind=self.kind, native_value=self.usd_per_barrel, native_unit="major_per_barrel",
                       target_unit="settlement_ticks" if future else "spot_quote_cents",
                       context={"currency": "USD", "reference_id": self.reference_id, "tick_scale": 100,
                                "price_basis": "named_contract_settlement" if future else "spot_reference"})


def named_contract_mark_change(previous: Quote, current: Quote, signed_contracts: int,
                               barrels_per_contract: int, last_trade: date) -> dict:
    """Exact stipulated fixed signed exposure multiplied by settlement difference."""
    require(type(last_trade) is date and previous.label < current.label <= last_trade,
            "ordered named-contract marks no later than declared final trade")
    require(previous.kind == current.kind == "futures_settlement_quote",
            "same named futures contract settlement required")
    require(type(signed_contracts) is int and 0 < abs(signed_contracts) <= 10000,
            "explicit nonzero signed hypothetical contracts")
    require(type(barrels_per_contract) is int and 0 < barrels_per_contract <= 100000,
            "explicit positive contract barrel multiplier")
    a, b = compatible(previous.receipt(), current.receipt())
    delta = b - a
    ticks = delta * 100
    require(ticks.denominator == 1, "integer cent tick difference")
    cash = delta * signed_contracts * barrels_per_contract
    minor = cash * 100
    require(minor.denominator == 1, "integer cent cash mark arithmetic")
    # Price-relative for positive same-contract references only; never classify
    # it as a funded return or continue through zero/negative prices.
    ratio = (b - a) / a if a > 0 and b > 0 else None
    return {"reference_id": previous.reference_id, "previous_label": previous.label.isoformat(),
            "current_label": current.label.isoformat(), "previous_settlement_ticks": int(a * 100),
            "current_settlement_ticks": int(b * 100), "change_ticks": int(ticks),
            "hypothetical_signed_contracts": signed_contracts, "barrels_per_contract": barrels_per_contract,
            "hypothetical_mark_cash_pnl_minor": int(minor),
            "positive_quote_relative_not_return": str(ratio) if ratio is not None else None,
            "log_return": None, "portfolio_return": None,
            "actual_variation_cash_minor": None, "actual_holding": None,
            "at_last_trade_boundary": current.label == last_trade, "actual_delivery_settlement": None,
            "historical_receipt_utc": None}


def same_label_spot_context(future: Quote, spot: Quote) -> dict:
    require(future.kind == "futures_settlement_quote" and spot.kind == "commodity_spot_quote"
            and future.label == spot.label, "exact distinct futures/spot same-date labels required")
    f = Fraction(future.receipt()["canonical_value"])
    s = Fraction(spot.receipt()["canonical_value"])
    return {"label": future.label.isoformat(), "future_minus_spot_quote_usd_per_barrel": str(f - s),
            "same_instant_verified": False, "arbitrage_profit": None, "historical_receipt_utc": None}


def implied_deferred_reference(near: Quote, near_minus_deferred: str, deferred_id: str) -> dict:
    """Arithmetic inversion of a stated calendar difference; not an observed second quote."""
    require(near.kind == "futures_settlement_quote" and deferred_id != near.reference_id,
            "distinct deferred contract required")
    # Different typed quote for the stated near-minus-deferred difference.
    x = convert(kind="futures_calendar_spread_quote", native_value=near_minus_deferred,
                native_unit="major_per_barrel", target_unit="spread_ticks",
                context={"currency": "USD", "near_id": near.reference_id, "deferred_id": deferred_id,
                         "tick_scale": 100, "price_basis": "near_minus_deferred"})
    n = Fraction(near.receipt()["canonical_value"])
    spread = Fraction(x["canonical_value"])
    return {"near": near.reference_id, "deferred": deferred_id, "label": near.label.isoformat(),
            "near_minus_deferred_usd_per_barrel": str(spread),
            "implied_deferred_usd_per_barrel": str(n - spread),
            "derived_not_observed": True, "actual_deferred_settlement": None,
            "actual_roll_execution": None}


def reviewed_april2020_archive_alias(label: date, slot: int) -> str | None:
    """Map only checked EIA front/next labels around the documented expiry."""
    require(type(label) is date and type(slot) is int and slot in (1, 2),
            "exact date and supported archive slot")
    if label in (date(2020, 4, 17), date(2020, 4, 20), date(2020, 4, 21)):
        return "NYMEX_CL_2020_05" if slot == 1 else "NYMEX_CL_2020_06"
    if label == date(2020, 4, 22):
        return "NYMEX_CL_2020_06" if slot == 1 else "NYMEX_CL_2020_07"
    return None
