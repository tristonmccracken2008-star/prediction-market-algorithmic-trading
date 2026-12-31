from decimal import Decimal

import pytest

from eventmarket.execution import ExecutionService
from eventmarket.journal import Journal
from eventmarket.orderbook import Side, Snapshot
from eventmarket.portfolio import Portfolio, ReconciliationError
from eventmarket.risk import KillSwitch, OrderIntent, RiskGate, RiskLimits
from eventmarket.venue import Fault, SimulatedVenue

CASH = Decimal("100")
T0 = 10**18


class Clock:
    def __init__(self):
        self.now = T0

    def __call__(self):
        self.now += 1000
        return self.now


@pytest.fixture
def world(tmp_path):
    clock, venue, kill = Clock(), SimulatedVenue(CASH), KillSwitch(tmp_path / "KILL")

    def start():
        return ExecutionService(Journal(tmp_path / "j.jsonl"), venue, RiskGate(RiskLimits(), kill), kill, CASH, clock)

    def order(number, market="A", quantity=10):
        book = Snapshot(market, ((58, 50),), ((60, 4), (61, 50)), clock.now, clock.now)
        venue.books[market] = book
        return OrderIntent(str(number), market, Side.BUY_YES, 61, quantity, clock.now, clock.now), book

    return start, order, venue, kill


def test_nothing_is_sent_before_reconciliation(world):
    start, order, venue, _ = world
    assert start().submit(*order(1)).reasons == ("NOT_RECONCILED",)
    assert venue.requests == 0


def test_fill_matches_exchange_exactly(world):
    start, order, venue, _ = world
    service = start()
    service.reconcile()
    result = service.submit(*order(1))
    assert [(str(f.price), f.quantity) for f in result.fills] == [("0.6", 4), ("0.61", 6)]
    assert service.reconcile() == [] and service.portfolio.cash == venue.cash < CASH


@pytest.mark.parametrize("fault,executed", [(Fault.TIMEOUT_AFTER_ACCEPT, True), (Fault.TIMEOUT_BEFORE_ACCEPT, False)])
def test_unknown_outcome_blocks_and_is_never_resent(world, fault, executed):
    start, order, venue, kill = world
    service = start()
    service.reconcile()
    venue.next_fault = fault
    assert service.submit(*order(1)).status == "UNKNOWN"
    assert "ORDER_IN_DOUBT" in service.submit(*order(2, "B")).reasons
    service.journal.close()
    service = start()  # restart
    assert service.portfolio.unresolved == {"1"}
    assert "ORDER_IN_DOUBT" in service.submit(*order(3, "B")).reasons
    assert venue.requests == 1
    assert service.reconcile() == [] and not kill.active
    assert bool(service.portfolio.positions) is executed
    assert "DUPLICATE_ORDER" in service.submit(*order(1)).reasons


def test_missing_evidence_keeps_the_order_in_doubt(world):
    start, order, venue, _ = world
    service = start()
    service.reconcile()
    venue.next_fault, venue.history_complete = Fault.TIMEOUT_BEFORE_ACCEPT, False
    service.submit(*order(1))
    assert service.reconcile() == ["order 1 is still in doubt"]
    assert service.submit(*order(2, "B")).status == "REFUSED"


class Crash(BaseException):
    pass


@pytest.mark.parametrize("point", range(6))
def test_crash_at_every_journal_and_network_step(world, point):
    """Kill the process before or after each journal write and the request. A restart must always recover the truth."""
    start, order, venue, kill = world
    service = start()
    service.reconcile()
    steps = iter(range(100))

    def wrap(call):
        def wrapped(*args, **kwargs):
            if next(steps) == point:
                raise Crash
            result = call(*args, **kwargs)
            if next(steps) == point:
                raise Crash
            return result

        return wrapped

    service.journal.append = wrap(service.journal.append)
    venue_submit = venue.submit
    venue.submit = wrap(venue_submit)
    with pytest.raises(Crash):
        service.submit(*order(1))
    venue.submit = venue_submit
    service.journal.close()

    service = start()
    assert service.reconcile() == [] and not kill.active
    assert service.portfolio.cash == venue.cash and service.portfolio.positions == venue.view().positions
    assert venue.requests <= 1


def test_mismatch_trips_the_kill_switch(world):
    start, order, venue, kill = world
    service = start()
    venue.cash -= Decimal("0.01")
    assert service.reconcile() and kill.active
    venue.cash += Decimal("0.01")
    assert service.reconcile() == []
    assert "KILL_SWITCH" in service.submit(*order(1)).reasons  # it stays off until a person clears it


def test_settlement_and_realized_result(world):
    start, order, venue, _ = world
    service = start()
    service.reconcile()
    service.submit(*order(1))
    cost = sum(service.portfolio.cost.values())
    venue.settle("A", "BUY_YES")
    service.settle("A", "BUY_YES")
    assert service.reconcile() == []
    assert sum(service.portfolio.realized.values()) == 10 - cost
    with pytest.raises(ReconciliationError):
        service.settle("A", "BUY_YES")


def test_portfolio_rejects_contradictory_records():
    sent = {"kind": "SENDING", "ts_ns": 0, "order_id": "1", "market": "A", "side": "BUY_YES", "limit": "0.5", "quantity": 1}
    answer = {"kind": "RESPONSE", "ts_ns": 0, "order_id": "1", "outcome": "EXECUTED"}
    for records in ([sent, sent], [answer], [sent, {**answer, "fills": [["0.5", 2, "0"]]}],
                    [sent, {**answer, "fills": [["0.51", 1, "0"]]}]):
        with pytest.raises(ReconciliationError):
            Portfolio.from_records(records, CASH)
