"""Conditionally separate cash-settled crude options from options into futures.

Uses a caller-declared complete session calendar and explicit disposition;
not actual exercise, broker assignment, a clearing ledger or oil delivery.
"""
from __future__ import annotations

from datetime import date, timedelta

from quantai.data.economic_units import require
from quantai.multicurrency.model import symbol

REVIEWED_PRODUCTS = {
    "LC": ("european", "financial_cash"),
    "LO": ("american", "named_futures_position"),
}


def option_expiry_from_calendar(calendar: tuple[tuple[date, bool], ...], last_trade: date,
                                announced_expiry: date) -> date:
    """Require the third prior *declared* business day and supplied announced date."""
    require(type(last_trade) is date and type(announced_expiry) is date,
            "explicit date labels required")
    require(type(calendar) is tuple and 4 <= len(calendar) <= 366,
            "bounded complete calendar required")
    previous = None
    for d, is_business in calendar:
        require(type(d) is date and type(is_business) is bool, "explicit business-day flag")
        require(previous is None or d == previous + timedelta(days=1),
                "contiguous distinct calendar dates required")
        previous = d
    require(calendar[-1] == (last_trade, True), "calendar ends on declared futures last trade")
    business = [d for d, flag in calendar[:-1] if flag]
    require(len(business) >= 3, "three preceding declared business dates required")
    require(business[-3] == announced_expiry, "announced option expiry and reviewed rule differ")
    return announced_expiry


def disposition(*, product: str, kind: str, position: int, allocated: int, action: str,
                event_day: date, announced_expiry: date, future_last_trade: date,
                calendar: tuple[tuple[date, bool], ...], future_id: str, strike_ticks: int,
                settlement_reference_ticks: int | None) -> dict:
    """A single allocated fictional disposition with no assumed remaining contracts."""
    require(product in REVIEWED_PRODUCTS and kind in ("call", "put"), "reviewed product and payoff kind")
    style, mode = REVIEWED_PRODUCTS[product]
    symbol(future_id)
    require(type(position) is int and 0 < abs(position) <= 10000
            and type(allocated) is int and 0 < allocated <= abs(position), "explicit bounded allocated position")
    require(type(strike_ticks) is int and abs(strike_ticks) <= 10**9, "signed strike cent ticks")
    expiry = option_expiry_from_calendar(calendar, future_last_trade, announced_expiry)
    require(type(event_day) is date and event_day <= expiry
            and dict(calendar).get(event_day) is True, "event on declared business day no later than expiry")
    expected_action = "exercise" if position > 0 else "assignment"
    require(action in (expected_action, "expire_unexercised"), "explicit position-compatible disposition")
    if style == "european" or action == "expire_unexercised":
        require(event_day == expiry, "this disposition permitted only at declared expiry")
    if mode == "named_futures_position" or action == "expire_unexercised":
        require(settlement_reference_ticks is None, "no inferred spot/intrinsic cash for this disposition")
    elif settlement_reference_ticks is not None:
        require(type(settlement_reference_ticks) is int and abs(settlement_reference_ticks) <= 10**9,
                "exact bounded signed settlement reference")
    sign = 1 if position > 0 else -1
    direction = 1 if kind == "call" else -1
    cash, futures, entry = None, 0, None
    if action == "expire_unexercised":
        cash = 0  # no exercise cash, premium/fees not part of this scope
    elif mode == "financial_cash":
        if settlement_reference_ticks is not None:
            cash = sign * allocated * 1000 * max(0, direction*(settlement_reference_ticks-strike_ticks))
    else:
        futures = sign * direction * allocated
        entry = strike_ticks
        # Cash/variation/premium and any physical delivery are separate;
        # don't infer immediate intrinsic cash for the option into futures.
    complete = allocated == abs(position)
    return {"product": product, "style": style, "settlement_mode": mode,
            "event_day": event_day.isoformat(), "expiry": expiry.isoformat(),
            "action": action, "allocated_contracts": allocated, "unallocated_contracts": abs(position)-allocated,
            "expected_option_exercise_cash_minor": cash, "expected_named_futures_contracts": futures,
            "expected_named_future_id": future_id if futures else None,
            "expected_futures_entry_strike_ticks": entry,
            "all_allocated_option_exercise_cash_minor": cash if complete else None,
            "all_allocated_named_futures_contracts": futures if complete else None,
            "actual_settlement_cash_minor": None, "actual_futures_position": None,
            "actual_variation_cash_minor": None, "actual_physical_barrels": None,
            "actual_premium_or_fees_minor": None, "historical_receipt_utc": None,
            "scope": "fictional explicit disposition; declared calendar; conditional rule arithmetic"}


def compare_hypothetical_claim(expected: dict, claim: dict | None) -> dict:
    """Check explicit generated claim equality, never derive an actual cash ledger."""
    if claim is None:
        status = "claim_missing"
    else:
        require(type(claim) is dict and set(claim) == {"option_exercise_cash_minor",
                "named_futures_contracts", "named_future_id", "futures_entry_strike_ticks"},
                "exact isolated claim fields required")
        require((claim["option_exercise_cash_minor"] is None or type(claim["option_exercise_cash_minor"]) is int)
                and type(claim["named_futures_contracts"]) is int
                and (claim["futures_entry_strike_ticks"] is None or type(claim["futures_entry_strike_ticks"]) is int),
                "exact claim numeric fields required")
        if expected["settlement_mode"] == "financial_cash" and expected["expected_option_exercise_cash_minor"] is None:
            status = "expected_reference_missing"
        else:
            wanted = {k: expected["expected_"+k] for k in claim}
            status = "fictional_claim_matches" if claim == wanted else "fictional_claim_mismatch"
    return {"status": status, "actual_cash_moved": None, "actual_position_reconciled": None,
            "full_contract_scope": expected["unallocated_contracts"] == 0}
