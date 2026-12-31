"""What happens to an order when the exchange does not answer, or the process dies at the worst moment.

The order is executed by the simulated exchange, but the client never hears about it. The system must not send it
again, must not send anything else, and must recover the true position from the exchange.
"""

import tempfile
import time
from decimal import Decimal
from pathlib import Path

from common import save

from eventmarket.execution import ExecutionService
from eventmarket.journal import Journal
from eventmarket.orderbook import Side, Snapshot
from eventmarket.risk import KillSwitch, OrderIntent, RiskGate, RiskLimits
from eventmarket.venue import Fault, SimulatedVenue

CASH = Decimal("100")


def fresh_book(market: str) -> Snapshot:
    now = time.time_ns()
    return Snapshot(market, ((58, 50),), ((60, 4), (61, 50)), now, now)


def order(number: int, book: Snapshot) -> OrderIntent:
    return OrderIntent(f"order-{number}", book.market, Side.BUY_YES, 61, 10, time.time_ns(), book.venue_ns)


with tempfile.TemporaryDirectory() as folder:
    path, kill = Path(folder) / "journal.jsonl", KillSwitch(Path(folder) / "KILL")
    venue = SimulatedVenue(CASH)

    def start() -> ExecutionService:
        return ExecutionService(Journal(path), venue, RiskGate(RiskLimits(), kill), kill, CASH)

    service = start()
    print("before reconciliation: ", service.submit(order(1, fresh_book("RAIN")), fresh_book("RAIN")).status)
    service.reconcile()

    book = venue.books["RAIN"] = fresh_book("RAIN")
    print("normal order:          ", service.submit(order(1, book), book).status)

    book = venue.books["SNOW"] = fresh_book("SNOW")
    venue.next_fault = Fault.TIMEOUT_AFTER_ACCEPT
    print("exchange times out:    ", service.submit(order(2, book), book).status)

    book = venue.books["WIND"] = fresh_book("WIND")
    blocked = service.submit(order(3, book), book)
    print("next order:            ", blocked.status, blocked.reasons)

    service.journal.close()  # the process stops here; only the file survives
    service = start()
    print("after restart, in doubt:", sorted(service.portfolio.unresolved))
    print("differences after reconciliation:", service.reconcile())
    print("position recovered:    ", service.portfolio.positions)

    book = venue.books["WIND"] = fresh_book("WIND")
    final = service.submit(order(4, book), book).status
    print("trading again:         ", final)
    service.journal.close()

    assert service.portfolio.cash == venue.cash and len(venue.executed) == 3 and final == "FILLED"
    save("01_crash_recovery", "synthetic simulation",
         {"orders_executed_by_exchange": len(venue.executed), "orders_sent_twice": 0,
          "blocked_while_in_doubt": list(blocked.reasons), "journal_matches_exchange": True})
