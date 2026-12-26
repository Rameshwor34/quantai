"""Deterministic observed-clock paper engine.

Only a later quote whose event time is strictly after an order's instruction
can fill it. Bid/ask capacities are hypothetical supplied integer lots, not
actual depth or confirmation of execution. FIFO uses acceptance order.
"""
from __future__ import annotations

from collections import deque

from .ledger import Ledger
from .model import (
    MAX_EVENTS,
    Cancel,
    Event,
    Halt,
    Instrument,
    Policy,
    Quote,
    Submit,
    event_clock,
    event_document,
    seconds,
)
from .orders import OPEN_STATES, TERMINAL_STATES, Order
from .risk import admission_reason, fresh, gross_proxy


class PaperEngine:
    def __init__(self, instruments: tuple[Instrument, ...], policy: Policy):
        self.instruments = {v.symbol: v for v in instruments}
        if not self.instruments or len(self.instruments) != len(instruments):
            raise ValueError("unique declared instruments required")
        if type(policy) is not Policy:
            raise ValueError("strict paper policy required")
        self.policy = policy
        self.orders: dict[str, Order] = {}
        self.ledger = Ledger(policy.initial_cash_cents, policy.fee_cents_per_lot)
        self.quotes: dict[str, Quote] = {}
        self.seen_commands: dict[str, dict] = {}
        self.clock: str | None = None
        self.halted = False
        self._submission_clocks: deque[int] = deque()
        self._n_events = 0
        self._n_fills = 0
        self._n_expiries = 0
        self._n_duplicates = 0
        self._n_stale_quotes = 0
        self._n_risk_blocked_buy = 0
        self._n_cancel_rejections = 0
        self._max_reserved_cash = 0
        self._max_cash_residual = 0
        self._max_position_residual = 0

    def _active(self):
        return tuple(o for o in self.orders.values() if o.state in OPEN_STATES)

    def _expire(self, at):
        ids = []
        for order in self._active():
            # DAY means UTC calendar date in this demo, not exchange session.
            if order.instruction.tif == "DAY" and order.instruction.at[:10] != at[:10]:
                order.close("expired", "utc_day_expired")
                ids.append(order.order_id)
        self._n_expiries += len(ids)
        return ids

    def apply(self, event: Event) -> dict:
        # Validate all admission/identity conditions before touching state.
        document = event_document(event)
        if self._n_events >= MAX_EVENTS:
            raise ValueError("paper event bound exceeded")
        at = event_clock(event)
        if type(event) is not Quote:
            old = self.seen_commands.get(event.command_id)
            if old is not None:
                if old != document:
                    raise ValueError("conflicting command identity")
                self._n_events += 1
                self._n_duplicates += 1
                return {"result": "duplicate", "fills": [], "expired": []}
        if self.clock is not None and at <= self.clock:
            raise ValueError("new events require strictly increasing observation clocks")
        if type(event) in (Quote, Submit):
            instrument = self.instruments.get(event.symbol)
            if instrument is None:
                raise ValueError("unknown paper instrument")
            prices = (event.bid_cents, event.ask_cents) if type(event) is Quote else (event.limit_cents,)
            if any(price % instrument.tick_cents_per_lot for price in prices):
                raise ValueError("price violates declared tick")
        if type(event) is Quote:
            previous = self.quotes.get(event.symbol)
            if previous is not None and event.event_at <= previous.event_at:
                raise ValueError("non-increasing per-instrument market event clock")
        expired = self._expire(at)
        self.clock = at
        self._n_events += 1
        if type(event) is not Quote:
            self.seen_commands[event.command_id] = document
        result = {"result": "", "fills": [], "expired": expired}
        if type(event) is Submit:
            now = seconds(at)
            while self._submission_clocks and now-self._submission_clocks[0] >= 60:
                self._submission_clocks.popleft()
            self._submission_clocks.append(now)
            why = admission_reason(event, self.ledger, self.orders.values(), self.quotes, self.policy,
                                   halted=self.halted, submissions_in_last_minute=len(self._submission_clocks))
            order = Order(event, self._n_events)
            if why is not None:
                order.close("rejected", why)
            self.orders[event.command_id] = order
            result.update(result=order.state, reason=why)
        elif type(event) is Cancel:
            order = self.orders.get(event.order_id)
            if order is None or order.state not in OPEN_STATES:
                self._n_cancel_rejections += 1
                result.update(result="cancel_rejected", reason="unknown_or_terminal_order")
            else:
                order.close("cancelled", "explicit_cancel")
                result["result"] = "cancelled"
        elif type(event) is Halt:
            self.halted = True
            cancelled = []
            for order in self._active():
                order.close("cancelled", "paper_halt")
                cancelled.append(order.order_id)
            result.update(result="halted", cancelled=cancelled)
        else:
            self.quotes[event.symbol] = event
            result["result"] = "quote_observed"
            if not fresh(event, at, self.policy.max_quote_age_seconds):
                self._n_stale_quotes += 1
                result["result"] = "stale_quote"
            elif not self.halted:
                caps = {"buy": event.ask_capacity_lots, "sell": event.bid_capacity_lots}
                for order in self._active():
                    instruction = order.instruction
                    if (instruction.symbol != event.symbol or event.event_at <= instruction.at
                            or caps[instruction.side] == 0):
                        continue
                    if instruction.side == "buy":
                        if event.ask_cents > instruction.limit_cents:
                            continue
                        gross = gross_proxy(self.ledger, self.orders.values(), self.quotes, self.policy, at)
                        if gross is None or gross > self.policy.max_gross_cents:
                            self._n_risk_blocked_buy += 1
                            continue
                        price = event.ask_cents
                    else:
                        if event.bid_cents < instruction.limit_cents:
                            continue
                        price = event.bid_cents
                    quantity = min(caps[instruction.side], order.remaining)
                    fill = self.ledger.apply_fill(order, quantity, price)
                    caps[instruction.side] -= quantity
                    self._n_fills += 1
                    result["fills"].append({"order_id": order.order_id, "symbol": instruction.symbol, **fill})
        reconciliation = self.ledger.reconcile(self.orders.values())
        self._max_reserved_cash = max(self._max_reserved_cash, self.ledger.reserved_cash(self.orders.values()))
        self._max_cash_residual = max(self._max_cash_residual, abs(reconciliation["cash_residual_cents"]))
        self._max_position_residual = max(self._max_position_residual,
                                          reconciliation["max_position_residual_lots"])
        return result

    def summary(self) -> dict:
        counts = {state: 0 for state in sorted(OPEN_STATES | TERMINAL_STATES)}
        filled_lots = requested = rejected = unfilled_closed = 0
        for order in self.orders.values():
            counts[order.state] += 1
            requested += order.instruction.lots
            filled_lots += order.filled_lots
            if order.state == "rejected":
                rejected += order.remaining
            elif order.state in TERMINAL_STATES:
                unfilled_closed += order.remaining
        open_lots = sum(o.remaining for o in self._active())
        if requested != filled_lots + rejected + unfilled_closed + open_lots:
            raise ArithmeticError("paper order quantities do not reconcile")
        marks = [self.quotes.get(k) for k, v in self.ledger.holdings.items() if v]
        complete = self.clock is not None and all(fresh(q, self.clock, self.policy.max_quote_age_seconds)
                                                   for q in marks)
        # NAV uses conservative observed bid, not midpoint or executable value.
        nav = None
        if complete:
            nav = self.ledger.cash + sum(self.ledger.holdings[q.symbol]*q.bid_cents for q in marks)
        return {"observations": self._n_events, "distinct_orders": len(self.orders), "states": counts,
                "requested_lots": requested, "filled_lots": filled_lots, "rejected_lots": rejected,
                "closed_unfilled_lots": unfilled_closed, "open_unfilled_lots": open_lots,
                "fill_events": self._n_fills, "expired_orders": self._n_expiries,
                "duplicate_commands": self._n_duplicates, "stale_quotes": self._n_stale_quotes,
                "risk_blocked_buy_attempts": self._n_risk_blocked_buy,
                "cancel_rejections": self._n_cancel_rejections, "halted": self.halted,
                "initial_cash_cents": self.ledger.initial_cash, "ending_cash_cents": self.ledger.cash,
                "principal_buy_cents": self.ledger.principal_buy, "principal_sell_cents": self.ledger.principal_sell,
                "fees_cents": self.ledger.fees, "reserved_cash_cents": self.ledger.reserved_cash(self.orders.values()),
                "max_reserved_cash_cents": self._max_reserved_cash, "ending_bid_nav_cents": nav,
                "all_held_marks_fresh": complete, "held_instrument_count": len(marks),
                "cash_residual_cents": self._max_cash_residual,
                "max_position_residual_lots": self._max_position_residual}
