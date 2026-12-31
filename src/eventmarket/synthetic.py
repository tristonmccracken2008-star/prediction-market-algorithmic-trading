"""Synthetic data. Every number produced here is invented; none is fitted to an exchange or to a real asset."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy import stats

from .backtest import QuoteSeries
from .orderbook import Snapshot
from .replay import BookEvent

SECOND = 1_000_000_000


@dataclass(frozen=True)
class SyntheticMarket:
    """A contract that pays if a simulated index finishes above its starting value."""

    number: int
    day: int
    t: np.ndarray
    fair: np.ndarray  # true probability, which only the simulator knows
    quotes: QuoteSeries
    outcome_yes: bool


def event_markets(count: int = 200, *, seconds: int = 600, step: float = 0.1, quote_delay: float = 0.0,
                  half_spread: float = 0.01, per_day: int = 10, seed: int = 0) -> list[SyntheticMarket]:
    """Markets whose quotes follow the true probability after ``quote_delay`` seconds.

    With ``quote_delay=0`` the quotes are correct and no strategy can earn anything. With a positive delay the quotes
    are briefly out of date, which creates an edge that decays as the trader gets slower.
    """
    rng = np.random.default_rng(seed)
    steps = int(round(seconds / step))
    lag = int(round(quote_delay / step))
    markets = []
    for number in range(count):
        path = np.concatenate([[0.0], np.cumsum(rng.standard_normal(steps))])
        t = np.arange(steps + 1) * step
        remaining = steps - np.arange(steps + 1)
        with np.errstate(divide="ignore", invalid="ignore"):
            fair = stats.norm.cdf(path / np.sqrt(remaining))
        fair[-1] = float(path[-1] > 0)
        seen = np.concatenate([np.full(lag, fair[0]), fair[: len(fair) - lag]]) if lag else fair
        bid = np.clip(np.floor((seen - half_spread) * 100 + 1e-9) / 100, 0.01, 0.98)
        ask = np.clip(np.ceil((seen + half_spread) * 100 - 1e-9) / 100, 0.02, 0.99)
        size = rng.integers(20, 200, size=(2, steps + 1))
        markets.append(SyntheticMarket(number, number // per_day, t, fair, QuoteSeries(t, bid, ask, size[0], size[1]),
                                       bool(path[-1] > 0)))
    return markets


def stochastic_volatility_returns(periods: int, per_period: int, *, dof: float = 5.0, seed: int = 0) -> np.ndarray:
    """Returns with slow and fast volatility components and occasional large moves."""
    rng = np.random.default_rng(seed)
    slow = fast = 0.0
    out = np.empty(periods * per_period)
    for i in range(periods):
        slow = 0.995 * slow + 0.05 * rng.standard_normal()
        fast = 0.80 * fast + 0.25 * rng.standard_normal()
        level = 1e-3 * np.exp(slow + fast)
        shock = np.sqrt((dof - 2) / rng.chisquare(dof))  # shared by the period: a heavy-tailed period return
        out[i * per_period: (i + 1) * per_period] = level * shock * rng.standard_normal(per_period)
    return out


def book_events(market: str, count: int, *, connection: str = "A", mean_delay_ms: float = 20.0, seed: int = 0,
                price_seed: int = 0) -> list[BookEvent]:
    """Book updates for one market as received on one connection.

    Two calls with the same ``price_seed`` and different ``seed`` describe the same exchange events arriving over two
    connections with different network delays.
    """
    prices, network = np.random.default_rng(price_seed), np.random.default_rng(seed)
    middle, venue_ns, events = 50, 1_000 * SECOND, []
    previous_recv = 0
    for sequence in range(count):
        middle = int(np.clip(middle + prices.integers(-1, 2), 5, 95))
        venue_ns += int(prices.exponential(0.1) * SECOND) + 1
        bids = tuple((middle - 1 - i, int(prices.integers(10, 200))) for i in range(3))
        asks = tuple((middle + 1 + i, int(prices.integers(10, 200))) for i in range(3))
        recv_ns = max(previous_recv + 1, venue_ns + int(network.exponential(mean_delay_ms) * 1e6))
        previous_recv = recv_ns
        events.append(BookEvent(recv_ns, sequence, connection, Snapshot(market, bids, asks, venue_ns, recv_ns)))
    return events
