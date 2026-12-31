"""A simulated exchange for immediate-or-cancel orders, with the failures that matter most in practice.

The important case is a timeout: the client cannot tell whether the order was executed. ``Fault`` can place the failure
before or after the exchange has accepted the order; the client sees the same error either way.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from enum import Enum, auto

from .fees import QuadraticFee
from .orderbook import Fill, Snapshot
from .portfolio import VenueView
from .risk import OrderIntent


class Fault(Enum):
    NONE = auto()
    TIMEOUT_BEFORE_ACCEPT = auto()
    TIMEOUT_AFTER_ACCEPT = auto()
    REJECT = auto()


class VenueTimeout(Exception):
    """No answer arrived. The order may or may not have been executed."""


class VenueReject(Exception):
    """The exchange answered that the order was not accepted."""


@dataclass
class SimulatedVenue:
    cash: Decimal
    fee: QuadraticFee = field(default_factory=QuadraticFee)
    books: dict[str, Snapshot] = field(default_factory=dict)
    positions: dict[tuple[str, str], int] = field(default_factory=dict)
    executed: dict[str, list[Fill]] = field(default_factory=dict)
    history_complete: bool = True  # can the exchange prove that an order never arrived?
    next_fault: Fault = Fault.NONE
    requests: int = 0

    def submit(self, intent: OrderIntent) -> list[Fill]:
        self.requests += 1
        fault, self.next_fault = self.next_fault, Fault.NONE
        if fault is Fault.TIMEOUT_BEFORE_ACCEPT:
            raise VenueTimeout("no answer")
        if fault is Fault.REJECT:
            raise VenueReject("not accepted")
        if intent.order_id in self.executed:
            raise VenueReject("duplicate order")
        fills = self.books[intent.market].take(intent.side, intent.limit_cents, intent.quantity, self.fee)
        self.executed[intent.order_id] = fills
        for fill in fills:
            key = (intent.market, str(intent.side))
            self.cash -= fill.cost
            self.positions[key] = self.positions.get(key, 0) + fill.quantity
        if fault is Fault.TIMEOUT_AFTER_ACCEPT:
            raise VenueTimeout("no answer")
        return fills

    def lookup(self, order_id: str) -> list[Fill] | None:
        """Fills for an order the exchange knows about, otherwise ``None``."""
        return self.executed.get(order_id)

    def settle(self, market: str, winner: str) -> None:
        for key in [k for k in self.positions if k[0] == market]:
            quantity = self.positions.pop(key)
            if key[1] == winner:
                self.cash += quantity

    def view(self) -> VenueView:
        return VenueView(self.cash, {k: v for k, v in self.positions.items() if v})
