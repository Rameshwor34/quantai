"""Paper limit-order state machine; terminal records are never reactivated."""
from __future__ import annotations

from dataclasses import dataclass

from .model import MAX_EVENTS, Submit, integer

OPEN_STATES = frozenset({"open", "partial"})
TERMINAL_STATES = frozenset({"filled", "cancelled", "expired", "rejected"})


@dataclass(slots=True)
class Order:
    instruction: Submit
    ordinal: int
    state: str = "open"
    filled_lots: int = 0
    reason: str | None = None

    def __post_init__(self):
        if (type(self.instruction) is not Submit or self.state != "open"
                or type(self.filled_lots) is not int or self.filled_lots != 0
                or self.reason is not None):
            raise ValueError("order must start open and unfilled")
        integer(self.ordinal, "order ordinal", 1, MAX_EVENTS)

    @property
    def order_id(self) -> str:
        return self.instruction.command_id

    @property
    def remaining(self) -> int:
        return self.instruction.lots - self.filled_lots

    def fill(self, lots: int) -> None:
        if self.state not in OPEN_STATES:
            raise ValueError("cannot fill closed order")
        integer(lots, "fill lots", 1, self.remaining)
        self.filled_lots += lots
        self.state = "filled" if not self.remaining else "partial"

    def close(self, state: str, reason: str) -> None:
        if self.state not in OPEN_STATES or state not in {"cancelled", "expired", "rejected"}:
            raise ValueError("invalid terminal transition")
        if state == "rejected" and self.filled_lots:
            raise ValueError("cannot reject a partial order")
        self.state = state
        self.reason = reason
