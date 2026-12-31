"""Pre-trade risk gate and kill switch.

``RiskGate.evaluate`` checks every rule and returns *all* the reasons for a refusal, not only the first one. An
approved order comes with a single-use approval that is bound to that exact order and expires quickly, so it cannot be
reused, applied to different terms, or held back and sent later. The limits in this file are illustrative.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from decimal import Decimal
from enum import StrEnum
from pathlib import Path

from .fees import QuadraticFee
from .orderbook import Side, Snapshot

SECOND = 1_000_000_000


@dataclass(frozen=True)
class OrderIntent:
    order_id: str
    market: str
    side: Side
    limit_cents: int
    quantity: int
    decided_ns: int
    book_venue_ns: int  # the book the decision was based on

    @property
    def limit(self) -> Decimal:
        return Decimal(self.limit_cents) / 100


class Reason(StrEnum):
    KILL_SWITCH = "KILL_SWITCH"
    ORDER_IN_DOUBT = "ORDER_IN_DOUBT"
    NOT_RECONCILED = "NOT_RECONCILED"
    DUPLICATE_ORDER = "DUPLICATE_ORDER"
    INVALID_ORDER = "INVALID_ORDER"
    WRONG_MARKET = "WRONG_MARKET"
    CROSSED_BOOK = "CROSSED_BOOK"
    STALE_BOOK = "STALE_BOOK"
    STALE_DECISION = "STALE_DECISION"
    TIME_FROM_FUTURE = "TIME_FROM_FUTURE"
    BOOK_CHANGED = "BOOK_CHANGED"
    NOT_MARKETABLE = "NOT_MARKETABLE"
    ORDER_SIZE = "ORDER_SIZE"
    MARKET_EXPOSURE = "MARKET_EXPOSURE"
    TOTAL_EXPOSURE = "TOTAL_EXPOSURE"
    DAILY_LOSS = "DAILY_LOSS"
    ORDER_COUNT = "ORDER_COUNT"
    CASH = "CASH"


@dataclass(frozen=True)
class RiskLimits:
    max_order_cost: Decimal = Decimal("10")
    max_market_cost: Decimal = Decimal("10")
    max_open_cost: Decimal = Decimal("50")
    max_daily_loss: Decimal = Decimal("20")
    max_orders_per_day: int = 50
    max_book_age_ns: int = 2 * SECOND
    max_decision_age_ns: int = SECOND
    approval_life_ns: int = SECOND // 4


@dataclass(frozen=True)
class RiskContext:
    """The account as rebuilt from the journal. Open positions count at full cost: the worst case is a total loss."""

    cash: Decimal
    open_cost: dict[str, Decimal] = field(default_factory=dict)
    realized_today: Decimal = Decimal(0)
    orders_today: int = 0
    seen_order_ids: frozenset[str] = frozenset()
    in_doubt: bool = False
    reconciled: bool = True


@dataclass(frozen=True)
class Approval:
    intent: OrderIntent
    expires_ns: int


@dataclass(frozen=True)
class Decision:
    reasons: tuple[Reason, ...]
    approval: Approval | None

    @property
    def approved(self) -> bool:
        return self.approval is not None


class ApprovalError(RuntimeError):
    pass


class KillSwitch:
    """Persistent stop. It survives a restart, and only an explicit ``clear`` with a note removes it."""

    def __init__(self, path: str | Path):
        self.path = Path(path)

    @property
    def active(self) -> bool:
        return self.path.exists()

    def trip(self, reason: str, now_ns: int) -> None:
        if self.active:
            return  # keep the first reason
        temporary = self.path.with_suffix(".tmp")
        with open(temporary, "w") as handle:
            json.dump({"reason": reason, "at_ns": now_ns}, handle)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, self.path)

    def reason(self) -> str | None:
        if not self.active:
            return None
        try:
            return json.loads(self.path.read_text())["reason"]
        except (ValueError, KeyError, OSError):
            return "UNREADABLE"  # still active: a damaged file never means "go"

    def clear(self, note: str) -> None:
        if not note.strip():
            raise ValueError("a note explaining the reset is required")
        self.path.unlink(missing_ok=True)


class RiskGate:
    def __init__(self, limits: RiskLimits, kill: KillSwitch, fee: QuadraticFee | None = None):
        self.limits, self.kill, self.fee = limits, kill, fee or QuadraticFee()
        self._live: dict[int, Approval] = {}

    def evaluate(self, intent: OrderIntent, book: Snapshot, context: RiskContext, now_ns: int) -> Decision:
        limits, reasons = self.limits, []

        def refuse_if(condition: bool, reason: Reason) -> None:
            if condition:
                reasons.append(reason)

        refuse_if(self.kill.active, Reason.KILL_SWITCH)
        refuse_if(context.in_doubt, Reason.ORDER_IN_DOUBT)
        refuse_if(not context.reconciled, Reason.NOT_RECONCILED)
        refuse_if(intent.order_id in context.seen_order_ids, Reason.DUPLICATE_ORDER)
        valid = 1 <= intent.limit_cents <= 99 and intent.quantity > 0
        refuse_if(not valid, Reason.INVALID_ORDER)
        refuse_if(book.market != intent.market, Reason.WRONG_MARKET)
        refuse_if(book.crossed, Reason.CROSSED_BOOK)
        refuse_if(now_ns - book.venue_ns > limits.max_book_age_ns, Reason.STALE_BOOK)
        refuse_if(now_ns - intent.decided_ns > limits.max_decision_age_ns, Reason.STALE_DECISION)
        refuse_if(max(intent.decided_ns, book.venue_ns) > now_ns, Reason.TIME_FROM_FUTURE)
        refuse_if(intent.book_venue_ns != book.venue_ns, Reason.BOOK_CHANGED)
        if valid:
            offers = book.offers(intent.side)
            refuse_if(not offers or offers[0][0] > intent.limit_cents, Reason.NOT_MARKETABLE)
            # Reserve the most the order can cost, including the largest fee at or below the limit and rounding.
            fee_price = min(intent.limit, Decimal("0.5"))
            levels = max(1, sum(1 for price, _ in offers if price <= intent.limit_cents))
            worst = intent.limit * intent.quantity + self.fee.exact(intent.quantity, fee_price) + Decimal("0.01") * levels
            open_total = sum(context.open_cost.values(), Decimal(0))
            refuse_if(worst > limits.max_order_cost, Reason.ORDER_SIZE)
            refuse_if(context.open_cost.get(intent.market, Decimal(0)) + worst > limits.max_market_cost,
                      Reason.MARKET_EXPOSURE)
            refuse_if(open_total + worst > limits.max_open_cost, Reason.TOTAL_EXPOSURE)
            # Worst case for the day: every open position and this order lose everything.
            refuse_if(-context.realized_today + open_total + worst > limits.max_daily_loss, Reason.DAILY_LOSS)
            refuse_if(worst > context.cash, Reason.CASH)
        refuse_if(context.orders_today >= limits.max_orders_per_day, Reason.ORDER_COUNT)
        if reasons:
            return Decision(tuple(reasons), None)
        approval = Approval(intent, now_ns + limits.approval_life_ns)
        self._live[id(approval)] = approval
        return Decision((), approval)

    def consume(self, approval: Approval, intent: OrderIntent, now_ns: int) -> None:
        """Use an approval once. A copy, a second use, different terms or an expired approval all fail."""
        if self._live.pop(id(approval), None) is not approval:
            raise ApprovalError("unknown or already used approval")
        if approval.intent != intent:
            raise ApprovalError("the approval is for a different order")
        if now_ns > approval.expires_ns:
            raise ApprovalError("the approval has expired")
