"""Fail-closed admission rules for synthetic paper orders.

Exposure is a deliberately conservative ask-price/limit proxy, not a market
risk model or a guarantee about future portfolio value.
"""
from __future__ import annotations

from .model import Policy, Quote, Submit, seconds
from .orders import OPEN_STATES


def fresh(quote: Quote | None, at: str, maximum_age: int) -> bool:
    return quote is not None and 0 <= seconds(at)-seconds(quote.event_at) <= maximum_age


def gross_proxy(ledger, orders, quotes, policy: Policy, at: str,
                candidate: Submit | None = None) -> int | None:
    exposure = 0
    for symbol, lots in ledger.holdings.items():
        if lots:
            quote = quotes.get(symbol)
            if not fresh(quote, at, policy.max_quote_age_seconds):
                return None
            exposure += lots * quote.ask_cents
    buys = [(o.instruction, o.remaining) for o in orders
            if o.state in OPEN_STATES and o.instruction.side == "buy"]
    if candidate is not None and candidate.side == "buy":
        buys.append((candidate, candidate.lots))
    for instruction, lots in buys:
        quote = quotes.get(instruction.symbol)
        if not fresh(quote, at, policy.max_quote_age_seconds):
            return None
        exposure += lots * max(instruction.limit_cents, quote.ask_cents)
    return exposure


def admission_reason(instruction: Submit, ledger, orders, quotes, policy: Policy,
                     *, halted: bool, submissions_in_last_minute: int) -> str | None:
    orders = tuple(orders)
    if halted:
        return "paper_halted"
    if submissions_in_last_minute > policy.max_submissions_per_minute:
        return "submission_rate_limit"
    if not fresh(quotes.get(instruction.symbol), instruction.at, policy.max_quote_age_seconds):
        return "missing_or_stale_quote"
    if instruction.limit_cents*instruction.lots > policy.max_order_notional_cents:
        return "order_notional_limit"
    if sum(o.state in OPEN_STATES for o in orders) >= policy.max_open_orders:
        return "open_order_limit"
    if instruction.side == "sell":
        if instruction.limit_cents < policy.fee_cents_per_lot:
            return "sale_limit_below_fee"
        available = ledger.holdings.get(instruction.symbol, 0)-ledger.reserved_lots(
            orders, instruction.symbol)
        if instruction.lots > available:
            return "insufficient_unreserved_lots"
        return None
    required = instruction.lots*(instruction.limit_cents+policy.fee_cents_per_lot)
    if required > ledger.cash-ledger.reserved_cash(orders):
        return "insufficient_unreserved_cash"
    symbols = {k for k, lots in ledger.holdings.items() if lots}
    symbols |= {o.instruction.symbol for o in orders
                if o.state in OPEN_STATES and o.instruction.side == "buy"}
    symbols.add(instruction.symbol)
    if len(symbols) > policy.max_positions:
        return "position_limit"
    gross = gross_proxy(ledger, orders, quotes, policy, instruction.at, instruction)
    if gross is None:
        return "missing_or_stale_exposure_mark"
    if gross > policy.max_gross_cents:
        return "gross_limit"
    return None
