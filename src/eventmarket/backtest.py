"""Cost-aware backtesting on arrays of quotes.

Rules applied to every simulated trade:

* the decision uses only quotes received by the decision time;
* the order reaches the exchange after a delay and trades at the quote in force then;
* the price paid is the displayed ask, never the midpoint;
* size is limited by displayed depth, and the order is cancelled if the price has moved past its limit;
* fees are charged per contract, before rounding to the cent.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class QuoteSeries:
    """Best quotes for one market. Prices are dollars per YES contract."""

    t: np.ndarray  # seconds at which each quote came into force
    bid: np.ndarray
    ask: np.ndarray
    bid_size: np.ndarray
    ask_size: np.ndarray

    def index_at(self, when: float) -> int:
        """Index of the quote in force at ``when``; -1 before the first quote."""
        return int(np.searchsorted(self.t, when, side="right") - 1)


@dataclass(frozen=True)
class Signal:
    market: int
    day: int
    t: float
    buy_yes: bool
    limit: float


@dataclass(frozen=True)
class TradeResult:
    market: int
    day: int
    filled: int
    price: float
    fee: float  # per contract
    buy_yes: bool
    executed_t: float

    def net(self, outcome_yes: bool) -> float:
        """Profit or loss per contract if held to settlement."""
        return float(self.buy_yes == outcome_yes) - self.price - self.fee


def fee_per_contract(price: float, rate: float) -> float:
    return rate * price * (1 - price)


def execute(signal: Signal, quotes: QuoteSeries, latency: float, quantity: int, fee_rate: float) -> TradeResult | None:
    """Simulate one immediate-or-cancel order. ``None`` means that it did not trade."""
    arrival = signal.t + latency
    i = quotes.index_at(arrival)
    if i < 0:
        return None
    price = quotes.ask[i] if signal.buy_yes else 1 - quotes.bid[i]
    size = quotes.ask_size[i] if signal.buy_yes else quotes.bid_size[i]
    if price > signal.limit + 1e-9 or size < 1:
        return None
    return TradeResult(signal.market, signal.day, int(min(size, quantity)), float(price),
                       fee_per_contract(float(price), fee_rate), signal.buy_yes, arrival)


def markout(trade: TradeResult, quotes: QuoteSeries, horizon: float) -> float:
    """Midpoint ``horizon`` seconds after the trade minus the price paid, before fees.

    A markout separates "the price moved our way" from the much noisier final settlement.
    """
    i = quotes.index_at(trade.executed_t + horizon)
    middle = (quotes.bid[i] + quotes.ask[i]) / 2
    return float((middle if trade.buy_yes else 1 - middle) - trade.price)
