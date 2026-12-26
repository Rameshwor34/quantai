"""Integer-cent, long-only paper ledger with explicit reservations."""
from __future__ import annotations

from dataclasses import dataclass, field

from .model import MAX_PRICE_CENTS, integer
from .orders import OPEN_STATES, Order


@dataclass(slots=True)
class Ledger:
    initial_cash: int
    fee_per_lot: int
    cash: int = field(init=False)
    holdings: dict[str, int] = field(default_factory=dict)
    principal_buy: int = 0
    principal_sell: int = 0
    fees: int = 0
    bought: dict[str, int] = field(default_factory=dict)
    sold: dict[str, int] = field(default_factory=dict)

    def __post_init__(self):
        self.cash = integer(self.initial_cash, "cash", 1)
        integer(self.fee_per_lot, "fee", 0, 10**6)

    def reserved_cash(self, orders) -> int:
        return sum(o.remaining * (o.instruction.limit_cents + self.fee_per_lot)
                   for o in orders if o.state in OPEN_STATES and o.instruction.side == "buy")

    def reserved_lots(self, orders, symbol) -> int:
        return sum(o.remaining for o in orders if o.state in OPEN_STATES
                   and o.instruction.side == "sell" and o.instruction.symbol == symbol)

    def apply_fill(self, order: Order, lots: int, price: int) -> dict:
        if order.state not in OPEN_STATES:
            raise ValueError("cannot fill closed order")
        instruction = order.instruction
        integer(lots, "fill lots", 1, order.remaining)
        integer(price, "fill price", 1, MAX_PRICE_CENTS)
        symbol = instruction.symbol
        side = instruction.side
        gross, fee = lots*price, lots*self.fee_per_lot
        old_qty = self.holdings.get(symbol, 0)
        if side == "buy":
            if price > instruction.limit_cents or gross + fee > self.cash:
                raise ValueError("buy breaches limit or cash")
            self.cash -= gross + fee
            self.principal_buy += gross
            self.holdings[symbol] = old_qty + lots
            self.bought[symbol] = self.bought.get(symbol, 0) + lots
        else:
            if price < instruction.limit_cents or lots > old_qty or fee > gross:
                raise ValueError("sell breaches limit, cash or holdings")
            self.cash += gross - fee
            self.principal_sell += gross
            self.holdings[symbol] = old_qty - lots
            self.sold[symbol] = self.sold.get(symbol, 0) + lots
        self.fees += fee
        order.fill(lots)
        return {"side": side, "lots": lots, "price_cents": price,
                "gross_cents": gross, "fee_cents": fee}

    def reconcile(self, orders) -> dict:
        orders = tuple(orders)
        cash_expected = self.initial_cash - self.principal_buy + self.principal_sell - self.fees
        reserved_cash = self.reserved_cash(orders)
        keys = set(self.holdings) | set(self.bought) | set(self.sold)
        position_residual = max((abs(self.holdings.get(k, 0) - self.bought.get(k, 0)
                                     + self.sold.get(k, 0)) for k in keys), default=0)
        sell_reserve_excess = max((self.reserved_lots(orders, k) - self.holdings.get(k, 0)
                                   for k in keys | {o.instruction.symbol for o in orders}), default=0)
        result = {"cash_residual_cents": self.cash-cash_expected,
                  "max_position_residual_lots": position_residual,
                  "reserved_cash_excess_cents": max(0, reserved_cash-self.cash),
                  "reserved_sell_excess_lots": max(0, sell_reserve_excess),
                  "nonnegative_cash_and_holdings": self.cash >= 0 and min(self.holdings.values(), default=0) >= 0}
        if (result["cash_residual_cents"] or position_residual or result["reserved_cash_excess_cents"]
                or result["reserved_sell_excess_lots"] or not result["nonnegative_cash_and_holdings"]):
            raise ArithmeticError("paper ledger reconciliation failed")
        return result
