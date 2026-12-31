"""Deterministic replay of recorded events.

* ``merge_streams`` combines recordings in receive order, with fixed tie-breaking.
* ``FirstArrival`` keeps the first copy when the same exchange event arrives on several connections.
* ``Replay`` feeds events to a strategy and executes its orders *after* a delay, against the book in force at that
  later time. A strategy can therefore never trade on the quote it reacted to unless that quote is still there.

The digest covers every decision and fill. Two runs over the same input must give the same digest.
"""

from __future__ import annotations

import hashlib
import heapq
from collections import OrderedDict
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, field

from .fees import QuadraticFee
from .orderbook import Fill, Side, Snapshot


@dataclass(frozen=True)
class BookEvent:
    recv_ns: int
    sequence: int
    connection: str
    book: Snapshot

    @property
    def key(self) -> tuple:
        return (self.book.market, self.book.venue_ns, self.book.bids, self.book.asks)


def merge_streams(streams: Iterable[Iterable[BookEvent]]) -> Iterator[BookEvent]:
    """Merge by receive time. Ties are broken by stream number and then sequence, so the order is reproducible."""

    def tagged(index: int, stream: Iterable[BookEvent]):
        for event in stream:
            yield event.recv_ns, index, event.sequence, event

    for *_, event in heapq.merge(*(tagged(i, s) for i, s in enumerate(streams)), key=lambda item: item[:3]):
        yield event


class FirstArrival:
    """Drops later copies of an event. Keys are forgotten after ``horizon_ns``, so memory stays bounded."""

    def __init__(self, horizon_ns: int = 10_000_000_000):
        self.horizon_ns = horizon_ns
        self.duplicates = 0
        self.gains_ns: list[int] = []  # how much earlier the first copy arrived
        self._seen: OrderedDict[tuple, int] = OrderedDict()

    def admit(self, event: BookEvent) -> bool:
        while self._seen and next(iter(self._seen.values())) < event.recv_ns - self.horizon_ns:
            self._seen.popitem(last=False)
        first = self._seen.get(event.key)
        if first is None:
            self._seen[event.key] = event.recv_ns
            return True
        self.duplicates += 1
        self.gains_ns.append(event.recv_ns - first)
        return False


@dataclass(frozen=True)
class Order:
    market: str
    side: Side
    limit_cents: int
    quantity: int


@dataclass(frozen=True)
class Trade:
    order: Order
    decided_ns: int
    executed_ns: int
    fills: tuple[Fill, ...]


Strategy = Callable[[BookEvent, dict[str, Snapshot]], Iterable[Order]]


@dataclass
class Replay:
    strategy: Strategy
    latency_ns: int
    fee: QuadraticFee = field(default_factory=QuadraticFee)
    trades: list[Trade] = field(default_factory=list)
    events: int = 0

    def run(self, events: Iterable[BookEvent]) -> str:
        books: dict[str, Snapshot] = {}
        pending: list[tuple[int, int, int, Order]] = []  # arrival, number, decided, order
        number = 0
        digest = hashlib.sha256()

        def execute_until(now_ns: int) -> None:
            while pending and pending[0][0] < now_ns:
                arrival, _, decided, order = heapq.heappop(pending)
                fills = tuple(books[order.market].take(order.side, order.limit_cents, order.quantity, self.fee))
                trade = Trade(order, decided, arrival, fills)
                self.trades.append(trade)
                digest.update(repr(trade).encode())

        for event in events:
            execute_until(event.recv_ns)  # orders that arrive before this update see the earlier book
            books[event.book.market] = event.book
            self.events += 1
            for order in self.strategy(event, books):
                if order.market not in books:
                    raise ValueError("a strategy can only trade a market it has seen")
                heapq.heappush(pending, (event.recv_ns + self.latency_ns, number, event.recv_ns, order))
                number += 1
        execute_until(1 << 63)
        return digest.hexdigest()
