"""Rebuilds the account from the journal and compares it with the exchange.

The journal is the only source of the book. Anything missing, repeated or contradictory raises
``ReconciliationError``: the state is never repaired or guessed.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

from .risk import RiskContext

ZERO = Decimal(0)
DAY_NS = 86_400 * 1_000_000_000


class ReconciliationError(RuntimeError):
    pass


@dataclass(frozen=True)
class VenueView:
    """What the exchange reports."""

    cash: Decimal
    positions: dict[tuple[str, str], int]


@dataclass
class Portfolio:
    cash: Decimal
    positions: dict[tuple[str, str], int] = field(default_factory=dict)  # (market, side) -> contracts
    cost: dict[tuple[str, str], Decimal] = field(default_factory=dict)
    fees: Decimal = ZERO
    realized: dict[int, Decimal] = field(default_factory=dict)  # day number -> settled profit or loss
    sent: dict[str, dict] = field(default_factory=dict)
    unresolved: set[str] = field(default_factory=set)
    settled: set[str] = field(default_factory=set)

    @classmethod
    def from_records(cls, records: list[dict], starting_cash: Decimal) -> "Portfolio":
        book = cls(Decimal(starting_cash))
        for record in records:
            book.apply(record)
        return book

    def apply(self, record: dict) -> None:
        kind = record["kind"]
        if kind == "SENDING":
            order_id = record["order_id"]
            if order_id in self.sent:
                raise ReconciliationError(f"order {order_id} was sent twice")
            self.sent[order_id] = record
            self.unresolved.add(order_id)
        elif kind in ("RESPONSE", "RESOLVED"):
            order_id = record["order_id"]
            if order_id not in self.unresolved:
                raise ReconciliationError(f"{kind} for {order_id}, which is not waiting for one")
            if record["outcome"] == "UNKNOWN":
                return  # still in doubt
            self._fill(self.sent[order_id], record)
            self.unresolved.discard(order_id)
        elif kind == "SETTLED":
            self._settle(record)

    def _fill(self, order: dict, record: dict) -> None:
        filled = 0
        key = (order["market"], order["side"])
        for price, quantity, fee in record.get("fills", []):
            price, fee, quantity = Decimal(price), Decimal(fee), int(quantity)
            if price > Decimal(order["limit"]):
                raise ReconciliationError(f"order {order['order_id']} filled above its limit")
            filled += quantity
            total = price * quantity + fee
            self.cash -= total
            self.fees += fee
            self.positions[key] = self.positions.get(key, 0) + quantity
            self.cost[key] = self.cost.get(key, ZERO) + total
        if filled > int(order["quantity"]):
            raise ReconciliationError(f"order {order['order_id']} filled more than its size")

    def _settle(self, record: dict) -> None:
        market, winner = record["market"], record["winner"]
        if market in self.settled:
            raise ReconciliationError(f"{market} settled twice")
        self.settled.add(market)
        day = record["ts_ns"] // DAY_NS
        for key in [k for k in self.positions if k[0] == market]:
            quantity, cost = self.positions.pop(key), self.cost.pop(key)
            payout = Decimal(quantity if key[1] == winner else 0)
            self.cash += payout
            self.realized[day] = self.realized.get(day, ZERO) + payout - cost

    def differences(self, venue: VenueView) -> list[str]:
        """Every disagreement with the exchange. The comparison is exact: there is no tolerance."""
        problems = []
        if self.cash != venue.cash:
            problems.append(f"cash: journal {self.cash}, exchange {venue.cash}")
        for key in sorted(self.positions.keys() | venue.positions.keys()):
            ours, theirs = self.positions.get(key, 0), venue.positions.get(key, 0)
            if ours != theirs:
                problems.append(f"position {key}: journal {ours}, exchange {theirs}")
        return problems

    def risk_context(self, now_ns: int, *, reconciled: bool) -> RiskContext:
        day = now_ns // DAY_NS
        exposure: dict[str, Decimal] = {}
        for (market, _side), cost in self.cost.items():
            exposure[market] = exposure.get(market, ZERO) + cost
        return RiskContext(
            cash=self.cash,
            open_cost=exposure,
            realized_today=self.realized.get(day, ZERO),
            orders_today=sum(1 for order in self.sent.values() if order["ts_ns"] // DAY_NS == day),
            seen_order_ids=frozenset(self.sent),
            in_doubt=bool(self.unresolved),
            reconciled=reconciled,
        )
