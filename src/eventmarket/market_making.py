"""Market-making simulator with first-in-first-out queues and informed traders.

A resting order earns the spread from uninformed traders and loses to informed ones, who trade just before the price
moves. The simulator shows how quickly a small informed share removes the profit. All parameters are illustrative.
"""

from __future__ import annotations

import random
from collections import OrderedDict
from dataclasses import dataclass
from itertools import count


@dataclass
class RestingOrder:
    owner: str
    side: str  # "bid" or "ask"
    price: int  # cents
    quantity: int
    number: int = 0


@dataclass(frozen=True)
class MakerFill:
    owner: str
    side: str
    price: int
    quantity: int


class QueueBook:
    """Price-time priority: the best price trades first, and within a price the oldest order trades first."""

    def __init__(self):
        self._numbers = count(1)
        self.levels: dict[str, dict[int, OrderedDict[int, RestingOrder]]] = {"bid": {}, "ask": {}}
        self.orders: dict[int, RestingOrder] = {}

    def add(self, order: RestingOrder) -> int:
        if order.side not in self.levels or not 1 <= order.price <= 99 or order.quantity <= 0:
            raise ValueError("invalid order")
        order.number = next(self._numbers)
        self.levels[order.side].setdefault(order.price, OrderedDict())[order.number] = order
        self.orders[order.number] = order
        return order.number

    def cancel(self, number: int) -> bool:
        order = self.orders.pop(number, None)
        if order is None:
            return False
        level = self.levels[order.side][order.price]
        del level[number]
        if not level:
            del self.levels[order.side][order.price]
        return True

    def best(self, side: str) -> int | None:
        prices = self.levels[side]
        return None if not prices else (max(prices) if side == "bid" else min(prices))

    def take(self, taker: str, quantity: int) -> list[MakerFill]:
        """A market order: ``taker`` is "buy" (trades with asks) or "sell" (trades with bids)."""
        side, fills = ("ask" if taker == "buy" else "bid"), []
        while quantity > 0 and (price := self.best(side)) is not None:
            number, order = next(iter(self.levels[side][price].items()))
            traded = min(quantity, order.quantity)
            fills.append(MakerFill(order.owner, side, price, traded))
            order.quantity -= traded
            quantity -= traded
            if order.quantity == 0:
                self.cancel(number)
        return fills


@dataclass(frozen=True)
class MakerConfig:
    steps: int = 20_000
    start: float = 50.0  # fair value in cents
    move: float = 3.0  # size of an informed move, in cents
    arrival: float = 0.2  # chance of a trade in each step
    informed: float = 0.1  # share of trades that come just before a move
    half_spread: int = 2
    size: int = 10
    queue_ahead: int = 50  # competing contracts already waiting at our price
    max_inventory: int = 200
    seed: int = 0


def simulate_maker(config: MakerConfig) -> dict:
    """Quote around the current value, let traders arrive, then move the value if the trader was informed.

    ``net_cents`` is a markout: each fill is valued at the fair value just after it. Later changes in the value of the
    inventory are pure noise here (they average to zero) and are reported separately as ``inventory_cents``.
    """
    rng = random.Random(config.seed)
    fair, cash, inventory = config.start, 0.0, 0
    contracts = informed_contracts = 0
    spread_income = adverse = 0.0
    for _ in range(config.steps):
        if rng.random() >= config.arrival:
            continue
        middle = round(fair)
        book = QueueBook()
        for side, price in (("bid", middle - config.half_spread), ("ask", middle + config.half_spread)):
            price = min(99, max(1, price))
            if config.queue_ahead:
                book.add(RestingOrder("others", side, price, config.queue_ahead))
            if (side == "bid" and inventory < config.max_inventory) or (
                    side == "ask" and inventory > -config.max_inventory):
                book.add(RestingOrder("us", side, price, config.size))
        informed = rng.random() < config.informed
        taker = "buy" if rng.random() < 0.5 else "sell"
        # Informed traders take everything on offer; others trade a random size and often do not reach our order.
        quantity = config.queue_ahead + config.size if informed else 1 + int(rng.expovariate(1 / 40))
        for fill in book.take(taker, quantity):
            if fill.owner != "us":
                continue
            sign = 1 if fill.side == "bid" else -1
            cash -= sign * fill.price * fill.quantity
            inventory += sign * fill.quantity
            contracts += fill.quantity
            informed_contracts += fill.quantity if informed else 0
            spread_income += sign * (fair - fill.price) * fill.quantity
            if informed:
                adverse -= config.move * fill.quantity
        if informed:
            fair += config.move if taker == "buy" else -config.move
        if not 20 <= fair <= 80:  # start again near the middle, closing inventory at fair value
            cash += inventory * fair
            inventory, fair = 0, config.start
    profit = cash + inventory * fair
    per = max(1, contracts)
    return {"contracts": contracts, "informed_share_of_fills": informed_contracts / per,
            "spread_income_cents": spread_income / per, "adverse_selection_cents": adverse / per,
            "net_cents": (spread_income + adverse) / per,
            "inventory_cents": (profit - spread_income - adverse) / per}
