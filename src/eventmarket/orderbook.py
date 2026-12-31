"""Order-book state for a binary contract.

Prices are integer cents of the YES contract (1 to 99). Buying NO at ``p`` is the same trade as selling YES at
``100 - p``, so one book serves both sides.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum

from .fees import QuadraticFee


class Side(StrEnum):
    BUY_YES = "BUY_YES"
    BUY_NO = "BUY_NO"


@dataclass(frozen=True)
class Fill:
    price: Decimal  # price paid for the contract bought (YES or NO), in dollars
    quantity: int
    fee: Decimal

    @property
    def cost(self) -> Decimal:
        return self.price * self.quantity + self.fee


@dataclass(frozen=True)
class Snapshot:
    """One book as received. ``venue_ns`` is when the exchange produced it, ``recv_ns`` when we received it."""

    market: str
    bids: tuple[tuple[int, int], ...]  # (price in cents, quantity), best first
    asks: tuple[tuple[int, int], ...]
    venue_ns: int
    recv_ns: int

    @property
    def crossed(self) -> bool:
        return bool(self.bids and self.asks and self.bids[0][0] >= self.asks[0][0])

    def offers(self, side: Side) -> tuple[tuple[int, int], ...]:
        """Levels available to a buyer of ``side``, cheapest first, priced in the contract being bought."""
        if side is Side.BUY_YES:
            return self.asks
        return tuple((100 - price, quantity) for price, quantity in self.bids)

    def take(self, side: Side, limit_cents: int, quantity: int, fee: QuadraticFee) -> list[Fill]:
        """Fills for an immediate-or-cancel order: walk the displayed levels up to the limit, then stop."""
        fills = []
        for price, available in self.offers(side):
            if price > limit_cents or quantity <= 0:
                break
            taken = min(quantity, available)
            dollars = Decimal(price) / 100
            fills.append(Fill(dollars, taken, fee.charge(taken, dollars)))
            quantity -= taken
        return fills


class SequenceGap(Exception):
    """An update was missed. The book is unusable until the next full snapshot."""


class OrderBook:
    """Rebuilds a book from one snapshot plus numbered updates, and refuses to guess after a missed update."""

    def __init__(self, market: str):
        self.market = market
        self.valid = False
        self.sequence = -1
        self.gaps = 0
        self.venue_ns = self.recv_ns = 0
        self._levels: dict[str, dict[int, int]] = {"bid": {}, "ask": {}}

    def load(self, sequence: int, bids, asks, venue_ns: int, recv_ns: int) -> None:
        self._levels = {"bid": dict(bids), "ask": dict(asks)}
        self.sequence, self.venue_ns, self.recv_ns, self.valid = sequence, venue_ns, recv_ns, True

    def update(self, sequence: int, side: str, price: int, quantity: int, venue_ns: int, recv_ns: int) -> None:
        if self.valid and sequence <= self.sequence:
            return  # already applied
        if not self.valid or sequence != self.sequence + 1:
            if self.valid:
                self.gaps += 1
            self.valid = False
            raise SequenceGap(f"{self.market}: expected {self.sequence + 1}, received {sequence}")
        if quantity > 0:
            self._levels[side][price] = quantity
        else:
            self._levels[side].pop(price, None)
        self.sequence, self.venue_ns, self.recv_ns = sequence, venue_ns, recv_ns

    def snapshot(self, depth: int = 10) -> Snapshot:
        if not self.valid:
            raise SequenceGap(f"{self.market}: waiting for a full snapshot")
        bids = tuple(sorted(self._levels["bid"].items(), reverse=True)[:depth])
        asks = tuple(sorted(self._levels["ask"].items())[:depth])
        return Snapshot(self.market, bids, asks, self.venue_ns, self.recv_ns)
