"""Order execution with write-ahead logging and crash recovery.

The order of operations is the safety property:

1. the risk gate approves the order;
2. ``SENDING`` is written and flushed to disk;
3. the approval is used and the request leaves the process;
4. ``RESPONSE`` is written with the outcome.

A crash between 2 and 4 leaves a ``SENDING`` record with no outcome. That order is *in doubt*: nothing new is sent, and
it is never sent again. It can be resolved only by evidence from the exchange. Time passing is not evidence.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal

from .journal import Journal
from .orderbook import Fill, Snapshot
from .portfolio import Portfolio, ReconciliationError
from .risk import ApprovalError, KillSwitch, OrderIntent, RiskGate
from .venue import SimulatedVenue, VenueReject, VenueTimeout


@dataclass(frozen=True)
class Result:
    status: str  # REFUSED, FILLED, UNFILLED, REJECTED or UNKNOWN
    reasons: tuple[str, ...] = ()
    fills: tuple[Fill, ...] = ()


def _encode(fills: list[Fill]) -> list[list]:
    return [[str(f.price), f.quantity, str(f.fee)] for f in fills]


class ExecutionService:
    def __init__(self, journal: Journal, venue: SimulatedVenue, gate: RiskGate, kill: KillSwitch,
                 starting_cash: Decimal, clock: Callable[[], int] = time.time_ns):
        self.journal, self.venue, self.gate, self.kill, self.clock = journal, venue, gate, kill, clock
        self.portfolio = Portfolio.from_records(journal.records, starting_cash)
        self.reconciled = False  # every start is treated as a possible crash

    def _record(self, kind: str, *, sync: bool = True, **fields) -> None:
        self.portfolio.apply(self.journal.append(kind, self.clock(), sync=sync, **fields))

    def submit(self, intent: OrderIntent, book: Snapshot) -> Result:
        now = self.clock()
        context = self.portfolio.risk_context(now, reconciled=self.reconciled)
        decision = self.gate.evaluate(intent, book, context, now)
        if not decision.approved:
            reasons = tuple(str(r) for r in decision.reasons)
            self.journal.append("REFUSED", now, order_id=intent.order_id, reasons=list(reasons))
            return Result("REFUSED", reasons)
        self._record("SENDING", order_id=intent.order_id, market=intent.market, side=str(intent.side),
                     limit=str(intent.limit), quantity=intent.quantity)
        try:
            # Checked again after the disk write, which can be slow.
            self.gate.consume(decision.approval, intent, self.clock())
        except ApprovalError as error:
            self._record("RESPONSE", order_id=intent.order_id, outcome="NOT_SENT", detail=str(error))
            return Result("REFUSED", (str(error),))
        try:
            fills = self.venue.submit(intent)
        except VenueReject as error:
            self._record("RESPONSE", order_id=intent.order_id, outcome="REJECTED", detail=str(error))
            return Result("REJECTED", (str(error),))
        except VenueTimeout:
            self._record("RESPONSE", order_id=intent.order_id, outcome="UNKNOWN")
            return Result("UNKNOWN")
        self._book("RESPONSE", intent.order_id, fills)
        return Result("FILLED" if fills else "UNFILLED", fills=tuple(fills))

    def _book(self, kind: str, order_id: str, fills: list[Fill]) -> None:
        try:
            self._record(kind, order_id=order_id, outcome="EXECUTED", fills=_encode(fills))
        except ReconciliationError as error:
            self.reconciled = False
            self.kill.trip(str(error), self.clock())
            raise

    def reconcile(self) -> list[str]:
        """Resolve orders in doubt from exchange evidence, then require an exact match of cash and positions."""
        for order_id in sorted(self.portfolio.unresolved):
            fills = self.venue.lookup(order_id)
            if fills is not None:
                self._book("RESOLVED", order_id, fills)
            elif self.venue.history_complete:
                self._record("RESOLVED", order_id=order_id, outcome="NOT_EXECUTED")
        if self.portfolio.unresolved:
            self.reconciled = False
            return [f"order {order_id} is still in doubt" for order_id in sorted(self.portfolio.unresolved)]
        problems = self.portfolio.differences(self.venue.view())
        self.reconciled = not problems
        if problems:
            self.kill.trip("; ".join(problems), self.clock())
        return problems

    def settle(self, market: str, winner: str) -> None:
        self._record("SETTLED", market=market, winner=winner)
