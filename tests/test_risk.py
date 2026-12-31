from dataclasses import replace
from decimal import Decimal

import pytest

from eventmarket.guard import HostGuard
from eventmarket.orderbook import Side, Snapshot
from eventmarket.risk import (SECOND, ApprovalError, KillSwitch, OrderIntent, Reason, RiskContext, RiskGate,
                              RiskLimits)

NOW = 1000 * SECOND
BOOK = Snapshot("A", ((58, 50),), ((60, 50),), NOW, NOW)
ORDER = OrderIntent("1", "A", Side.BUY_YES, 60, 10, NOW, NOW)
CONTEXT = RiskContext(Decimal("100"))


@pytest.fixture
def gate(tmp_path):
    return RiskGate(RiskLimits(), KillSwitch(tmp_path / "KILL"))


def test_good_order_is_approved(gate):
    assert gate.evaluate(ORDER, BOOK, CONTEXT, NOW).approved


@pytest.mark.parametrize("reason,order,book,context,now", [
    (Reason.ORDER_IN_DOUBT, {}, {}, {"in_doubt": True}, NOW),
    (Reason.NOT_RECONCILED, {}, {}, {"reconciled": False}, NOW),
    (Reason.DUPLICATE_ORDER, {}, {}, {"seen_order_ids": frozenset({"1"})}, NOW),
    (Reason.INVALID_ORDER, {"quantity": 0}, {}, {}, NOW),
    (Reason.INVALID_ORDER, {"limit_cents": 100}, {}, {}, NOW),
    (Reason.WRONG_MARKET, {}, {"market": "B"}, {}, NOW),
    (Reason.CROSSED_BOOK, {}, {"bids": ((60, 1),)}, {}, NOW),
    (Reason.STALE_BOOK, {}, {}, {}, NOW + 3 * SECOND),
    (Reason.STALE_DECISION, {}, {}, {}, NOW + 3 * SECOND),
    (Reason.TIME_FROM_FUTURE, {}, {}, {}, NOW - 1),
    (Reason.BOOK_CHANGED, {}, {"venue_ns": NOW - 1}, {}, NOW),
    (Reason.NOT_MARKETABLE, {"limit_cents": 59}, {}, {}, NOW),
    (Reason.ORDER_SIZE, {"quantity": 17}, {}, {}, NOW),
    (Reason.MARKET_EXPOSURE, {}, {}, {"open_cost": {"A": Decimal(5)}}, NOW),
    (Reason.TOTAL_EXPOSURE, {}, {}, {"open_cost": {"B": Decimal(45)}}, NOW),
    (Reason.DAILY_LOSS, {}, {}, {"realized_today": Decimal(-15)}, NOW),
    (Reason.ORDER_COUNT, {}, {}, {"orders_today": 50}, NOW),
    (Reason.CASH, {}, {}, {"cash": Decimal("6")}, NOW),
])
def test_each_rule(gate, reason, order, book, context, now):
    decision = gate.evaluate(replace(ORDER, **order), replace(BOOK, **book), replace(CONTEXT, **context), now)
    assert reason in decision.reasons and not decision.approved


def test_all_reasons_are_reported(gate):
    gate.kill.trip("test", NOW)
    reasons = gate.evaluate(ORDER, BOOK, replace(CONTEXT, in_doubt=True, orders_today=99), NOW).reasons
    assert set(reasons) == {Reason.KILL_SWITCH, Reason.ORDER_IN_DOUBT, Reason.ORDER_COUNT}


def test_approval_is_single_use_bound_and_expiring(gate):
    approval = gate.evaluate(ORDER, BOOK, CONTEXT, NOW).approval
    with pytest.raises(ApprovalError):
        gate.consume(replace(approval), ORDER, NOW)  # an equal copy
    gate.consume(approval, ORDER, NOW)
    with pytest.raises(ApprovalError):
        gate.consume(approval, ORDER, NOW)
    with pytest.raises(ApprovalError):
        gate.consume(gate.evaluate(ORDER, BOOK, CONTEXT, NOW).approval, replace(ORDER, quantity=11), NOW)
    with pytest.raises(ApprovalError):
        gate.consume(gate.evaluate(ORDER, BOOK, CONTEXT, NOW).approval, ORDER, NOW + SECOND)


def test_reserved_cost_covers_every_possible_fill(gate):
    """The cost reserved by the gate must never be lower than what the order can really cost."""
    for limit in range(1, 100):
        book = replace(BOOK, bids=(), asks=tuple((p, 3) for p in range(max(1, limit - 4), limit + 1)))
        fills = book.take(Side.BUY_YES, limit, 15, gate.fee)
        order = replace(ORDER, limit_cents=limit, quantity=15)
        exact = replace(CONTEXT, cash=sum(f.cost for f in fills) - Decimal("0.01"))
        assert Reason.CASH in gate.evaluate(order, book, exact, NOW).reasons


def test_kill_switch_survives_restart_and_damage(tmp_path):
    kill = KillSwitch(tmp_path / "KILL")
    kill.trip("first", 1)
    kill.trip("second", 2)
    assert KillSwitch(tmp_path / "KILL").reason() == "first"
    (tmp_path / "KILL").write_text("{")
    assert kill.active and kill.reason() == "UNREADABLE"
    with pytest.raises(ValueError):
        kill.clear(" ")
    kill.clear("checked by hand")
    assert not kill.active


def test_host_guard():
    guard = HostGuard()
    assert guard.heartbeat(0, 0) is None
    assert guard.heartbeat(SECOND, SECOND) is None
    assert guard.heartbeat(3600 * SECOND, 2 * SECOND) == "SLEEP_OR_CLOCK_STEP"
    assert guard.heartbeat(3610 * SECOND, 12 * SECOND) == "PROCESS_STALLED"
    assert guard.heartbeat(3611 * SECOND, 0) == "MONOTONIC_CLOCK_WENT_BACK"
